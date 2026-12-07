#!/usr/bin/env node
/* Reproduce Node.js pool queueing and acquisition timeouts against the local lab. */
const fs = require('fs');
const path = require('path');
const { performance } = require('perf_hooks');
const { Pool } = require('pg');
const Redis = require('ioredis');
const { Agent, request } = require('undici');

const root = path.resolve(__dirname, '..', '..');
const outputPath = path.join(root, 'results', 'node-exhaustion.txt');
const jsonPath = path.join(root, 'results', 'node-exhaustion.json');

const pgConfig = {
  host: process.env.PGHOST || '127.0.0.1',
  port: Number(process.env.PGPORT || 55432),
  database: 'bench',
  user: 'bench',
  password: 'bench',
};
const httpBaseUrl = process.env.HTTP_BASE_URL || 'http://127.0.0.1:18080';

async function runParallel(worker, count) {
  return Promise.all(Array.from({ length: count }, (_, index) => worker(index)));
}

async function demoPgTimeout() {
  const pool = new Pool({ ...pgConfig, max: 2, connectionTimeoutMillis: 500 });
  const rows = await runParallel(async () => {
    const started = performance.now();
    try {
      const result = await pool.query('SELECT pg_backend_pid() AS id, pg_sleep(1.2)');
      return { ok: true, ms: performance.now() - started, connectionId: result.rows[0].id };
    } catch (error) {
      return { ok: false, ms: performance.now() - started, error: error.name, detail: error.message };
    }
  }, 6);
  const finalMetrics = { totalCount: pool.totalCount, idleCount: pool.idleCount, waitingCount: pool.waitingCount };
  await pool.end();
  return {
    scenario: 'node-postgres max=2 connectionTimeoutMillis=500 concurrency=6',
    successes: rows.filter((row) => row.ok).length,
    errors: rows.filter((row) => !row.ok).length,
    error_types: [...new Set(rows.filter((row) => !row.ok).map((row) => row.error))],
    error_sample: rows.find((row) => !row.ok)?.detail || 'none',
    finalMetrics,
  };
}

async function demoIoredisSharedConnection() {
  const client = new Redis({ host: process.env.REDIS_HOST || '127.0.0.1', port: Number(process.env.REDIS_PORT || 56379) });
  const rows = await runParallel(async () => {
    const id = await client.call('CLIENT', 'ID');
    await client.incr('connection-pooling-demo-counter');
    return id;
  }, 12);
  client.disconnect();
  return {
    scenario: 'ioredis one shared client concurrency=12',
    unique_connection_ids: new Set(rows).size,
    connection_ids: [...new Set(rows)],
    note: 'ioredis multiplexes commands over the client connection; it is not a general-purpose pool',
  };
}

async function demoUndiciQueue() {
  const agent = new Agent({ connections: 2, pipelining: 1 });
  const startedAll = performance.now();
  const rows = await runParallel(async () => {
    const started = performance.now();
    const response = await request(`${httpBaseUrl}/slow?ms=1200`, { dispatcher: agent });
    const body = await response.body.json();
    return { ms: performance.now() - started, connectionId: body.connection_id };
  }, 6);
  await agent.close();
  return {
    scenario: 'undici Agent connections=2 concurrency=6 slow=1200ms',
    unique_connection_ids: new Set(rows.map((row) => row.connectionId)).size,
    connection_ids: [...new Set(rows.map((row) => row.connectionId))].sort((a, b) => a - b),
    wall_ms: Math.round((performance.now() - startedAll) * 10) / 10,
    max_request_ms: Math.round(Math.max(...rows.map((row) => row.ms)) * 10) / 10,
    note: 'excess requests wait for a connection instead of opening more sockets',
  };
}

function render(results) {
  const lines = [
    `node exhaustion demo · ${new Date().toISOString().slice(0, 10)}`,
    'services: postgres:16.11, redis:8.2.2, local HTTP target',
    '',
  ];
  for (const item of results) {
    lines.push(`$ ${item.scenario}`);
    for (const [key, value] of Object.entries(item)) {
      if (key !== 'scenario') lines.push(`  ${key}: ${typeof value === 'object' ? JSON.stringify(value) : value}`);
    }
    lines.push('');
  }
  return `${lines.join('\n')}\n`;
}

async function main() {
  const results = [await demoPgTimeout(), await demoIoredisSharedConnection(), await demoUndiciQueue()];
  const text = render(results);
  fs.mkdirSync(path.dirname(outputPath), { recursive: true });
  fs.writeFileSync(outputPath, text, 'utf8');
  fs.writeFileSync(jsonPath, JSON.stringify(results, null, 2), 'utf8');
  process.stdout.write(text);
}

main().catch((error) => {
  console.error(error);
  process.exit(1);
});
