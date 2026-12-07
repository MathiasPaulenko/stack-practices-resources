#!/usr/bin/env node
/* Measure direct connection setup versus pooled/shared reuse in Node.js. */
const fs = require('fs');
const path = require('path');
const { performance } = require('perf_hooks');
const { Client, Pool } = require('pg');
const mysql = require('mysql2/promise');
const Redis = require('ioredis');
const { Agent, request } = require('undici');

const root = path.resolve(__dirname, '..', '..');
const defaultOutput = path.join(root, 'results', 'benchmark-results.jsonl');

const pgConfig = {
  host: process.env.PGHOST || '127.0.0.1',
  port: Number(process.env.PGPORT || 55432),
  database: process.env.PGDATABASE || 'bench',
  user: process.env.PGUSER || 'bench',
  password: process.env.PGPASSWORD || 'bench',
};
const mysqlConfig = {
  host: process.env.MYSQL_HOST || '127.0.0.1',
  port: Number(process.env.MYSQL_PORT || 33306),
  database: process.env.MYSQL_DATABASE || 'bench',
  user: process.env.MYSQL_USER || 'bench',
  password: process.env.MYSQL_PASSWORD || 'bench',
};
const redisConfig = { host: process.env.REDIS_HOST || '127.0.0.1', port: Number(process.env.REDIS_PORT || 56379) };
const httpBaseUrl = process.env.HTTP_BASE_URL || 'http://127.0.0.1:18080';

function argValue(name, fallback) {
  const index = process.argv.indexOf(`--${name}`);
  return index === -1 ? fallback : process.argv[index + 1];
}

function percentile(values, pct) {
  if (!values.length) return 0;
  const ordered = [...values].sort((a, b) => a - b);
  return ordered[Math.min(ordered.length - 1, Math.max(0, Math.round((pct / 100) * (ordered.length - 1))))];
}

async function runParallel(worker, operations, concurrency) {
  const latencies = [];
  const ids = [];
  const errors = [];
  let next = 0;
  const started = performance.now();

  async function runner() {
    while (next < operations) {
      const index = next;
      next += 1;
      try {
        const result = await worker(index);
        latencies.push(result.ms);
        ids.push(result.connectionId);
      } catch (error) {
        errors.push(`${error.name}: ${error.message}`);
      }
    }
  }

  await Promise.all(Array.from({ length: concurrency }, () => runner()));
  return { latencies, ids, errors, wallMs: performance.now() - started };
}

function makeWorker(resource, mode, poolSize) {
  if (resource === 'postgres') {
    const pool = mode === 'pooled' ? new Pool({ ...pgConfig, max: poolSize, connectionTimeoutMillis: 2000 }) : null;
    return {
      async worker() {
        const started = performance.now();
        if (mode === 'direct') {
          const client = new Client(pgConfig);
          await client.connect();
          const result = await client.query('SELECT pg_backend_pid() AS id');
          await client.end();
          return { ms: performance.now() - started, connectionId: result.rows[0].id };
        }
        const result = await pool.query('SELECT pg_backend_pid() AS id');
        return { ms: performance.now() - started, connectionId: result.rows[0].id };
      },
      async close() {
        if (pool) await pool.end();
      },
      metrics: () => pool ? { totalCount: pool.totalCount, idleCount: pool.idleCount, waitingCount: pool.waitingCount } : {},
    };
  }

  if (resource === 'mysql') {
    const pool = mode === 'pooled' ? mysql.createPool({ ...mysqlConfig, connectionLimit: poolSize, waitForConnections: true, queueLimit: 0 }) : null;
    return {
      async worker() {
        const started = performance.now();
        const conn = mode === 'direct' ? await mysql.createConnection(mysqlConfig) : await pool.getConnection();
        try {
          const [rows] = await conn.query('SELECT CONNECTION_ID() AS id');
          return { ms: performance.now() - started, connectionId: rows[0].id };
        } finally {
          if (mode === 'direct') await conn.end();
          else conn.release();
        }
      },
      async close() {
        if (pool) await pool.end();
      },
      metrics: () => ({}),
    };
  }

  if (resource === 'redis') {
    const shared = mode === 'pooled' ? new Redis(redisConfig) : null;
    return {
      async worker() {
        const started = performance.now();
        if (mode === 'direct') {
          const client = new Redis(redisConfig);
          const id = await client.call('CLIENT', 'ID');
          client.disconnect();
          return { ms: performance.now() - started, connectionId: id };
        }
        const id = await shared.call('CLIENT', 'ID');
        return { ms: performance.now() - started, connectionId: id };
      },
      async close() {
        if (shared) shared.disconnect();
      },
      metrics: () => ({ note: mode === 'pooled' ? 'single shared ioredis connection, not a pool' : 'one client per operation' }),
    };
  }

  const pooledAgent = mode === 'pooled' ? new Agent({ connections: poolSize, pipelining: 1 }) : null;
  return {
    async worker() {
      const started = performance.now();
      if (mode === 'direct') {
        const agent = new Agent({ connections: 1, pipelining: 1 });
        const response = await request(`${httpBaseUrl}/fast`, { dispatcher: agent, headers: { connection: 'close' } });
        const body = await response.body.json();
        await agent.close();
        return { ms: performance.now() - started, connectionId: body.connection_id };
      }
      const response = await request(`${httpBaseUrl}/fast`, { dispatcher: pooledAgent });
      const body = await response.body.json();
      return { ms: performance.now() - started, connectionId: body.connection_id };
    },
    async close() {
      if (pooledAgent) await pooledAgent.close();
    },
    metrics: () => ({}),
  };
}

async function main() {
  const resource = argValue('resource', 'postgres');
  const mode = argValue('mode', 'direct');
  const operations = Number(argValue('operations', '240'));
  const concurrency = Number(argValue('concurrency', '12'));
  const poolSize = Number(argValue('pool-size', String(concurrency)));
  const warmup = Number(argValue('warmup', '24'));
  const output = argValue('output', defaultOutput);

  const implementation = makeWorker(resource, mode, poolSize);
  if (warmup) await runParallel(implementation.worker, Math.min(warmup, operations), concurrency);
  const measured = await runParallel(implementation.worker, operations, concurrency);
  const clientMetrics = implementation.metrics();
  await implementation.close();

  const successful = measured.latencies.length;
  const result = {
    measured_at: new Date().toISOString(),
    client: 'node',
    resource,
    mode,
    operations,
    successful_operations: successful,
    concurrency,
    pool_size: mode === 'pooled' ? poolSize : null,
    warmup_operations: Math.min(warmup, operations),
    wall_ms: Number(measured.wallMs.toFixed(2)),
    throughput_ops_per_sec: measured.wallMs ? Number(((successful / measured.wallMs) * 1000).toFixed(2)) : 0,
    mean_ms: successful ? Number((measured.latencies.reduce((sum, value) => sum + value, 0) / successful).toFixed(3)) : null,
    p50_ms: successful ? Number(percentile(measured.latencies, 50).toFixed(3)) : null,
    p95_ms: successful ? Number(percentile(measured.latencies, 95).toFixed(3)) : null,
    errors: measured.errors.length,
    error_samples: measured.errors.slice(0, 3),
    unique_connection_ids: new Set(measured.ids).size,
    client_metrics: clientMetrics,
  };

  fs.mkdirSync(path.dirname(output), { recursive: true });
  fs.appendFileSync(output, `${JSON.stringify(result)}\n`, 'utf8');
  console.log(
    `node   ${resource.padEnd(8)} ${mode.padEnd(6)} mean=${result.mean_ms}ms ` +
    `p95=${result.p95_ms}ms throughput=${result.throughput_ops_per_sec}ops/s ` +
    `unique_connections=${result.unique_connection_ids} errors=${result.errors}`,
  );
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
