const fs = require('fs');
const path = require('path');
const Redis = require('ioredis');

const ROOT = path.resolve(__dirname, '..');
const RESULTS = path.join(ROOT, 'results');
const REDIS_URL = process.env.REDIS_URL || 'redis://127.0.0.1:16379';
const KEY_COUNT = Number(process.env.RETENTION_KEYS || 100);
const DEFAULT_ENTRY_SIZES = '1,5,10,20,50,100';
const TEXT = 'order 12345 shipped from warehouse east';

function argValue(name, fallback) {
  const prefix = `--${name}=`;
  const found = process.argv.slice(2).find((arg) => arg.startsWith(prefix));
  return found ? found.slice(prefix.length) : fallback;
}

function entrySizes() {
  const raw = argValue('entries', process.env.RETENTION_ENTRIES || DEFAULT_ENTRY_SIZES);
  const values = [...new Set(String(raw).split(',').map((value) => Number(value.trim())))];
  if (!values.length || values.some((value) => !Number.isInteger(value) || value < 1)) {
    throw new Error(`invalid entry sizes: ${raw}`);
  }
  return values.sort((a, b) => a - b);
}

async function usedMemory(redis) {
  const info = await redis.info('memory');
  const match = info.match(/used_memory:(\d+)/);
  return Number(match[1]);
}

function summarizeSizes(sizes) {
  const sorted = [...sizes].sort((a, b) => a - b);
  const totalUsage = sorted.reduce((sum, value) => sum + value, 0);
  return {
    min: sorted[0],
    median: sorted[Math.floor(sorted.length / 2)],
    max: sorted[sorted.length - 1],
    averagePerStream: Math.round(totalUsage / sorted.length),
  };
}

async function measureEntrySize(redis, runId, entriesPerKey) {
  const prefix = `notifications:room:retention-${runId}-${entriesPerKey}`;
  const keys = Array.from({ length: KEY_COUNT }, (_, index) => `${prefix}-${index}`);
  const sizes = [];
  let before;
  let after;

  try {
    before = await usedMemory(redis);
    for (const key of keys) {
      const pipeline = redis.pipeline();
      for (let index = 0; index < entriesPerKey; index += 1) {
        pipeline.xadd(
          key,
          'MAXLEN', String(entriesPerKey),
          '*',
          'target', `room:retention-${index}`,
          'kind', 'info',
          'text', TEXT,
          'ts', '1797296539647',
          'instance', 'retention-measure',
        );
      }
      await pipeline.exec();
    }
    after = await usedMemory(redis);
    for (const key of keys) {
      sizes.push(Number(await redis.call('MEMORY', 'USAGE', key)));
    }
  } finally {
    if (keys.length) await redis.unlink(...keys).catch(() => 0);
  }

  const memoryUsageBytes = summarizeSizes(sizes);
  const memoryDeltaPerKey = after - before > 0 ? (after - before) / sizes.length : null;
  return {
    entriesPerKey,
    memoryUsageBytes,
    bytesPerEntry: Number((memoryUsageBytes.averagePerStream / entriesPerKey).toFixed(1)),
    usedMemoryDeltaBytesPerKey: memoryDeltaPerKey === null ? null : Math.round(memoryDeltaPerKey),
    projectionFor10000Targets: {
      usingMemoryUsageBytes: memoryUsageBytes.averagePerStream * 10_000,
      usingMemoryUsageMiB: Number(((memoryUsageBytes.averagePerStream * 10_000) / 1024 / 1024).toFixed(1)),
    },
  };
}

async function main() {
  const runId = new Date().toISOString().replace(/[-:T.Z]/g, '').slice(0, 14);
  const redis = new Redis(argValue('redis-url', REDIS_URL));
  const generatedAt = new Date().toISOString();
  const sizes = entrySizes();
  const samples = [];

  try {
    for (const entriesPerKey of sizes) {
      samples.push(await measureEntrySize(redis, runId, entriesPerKey));
    }
  } finally {
    await redis.quit().catch(() => {});
  }

  const redisUrl = argValue('redis-url', REDIS_URL).replace(/\/\/.*@/, '//<redacted>@');
  const caveat = 'MEMORY USAGE measures the Redis object, not key-space overhead or allocator fragmentation; exact sizes depend on payload shape, Redis version, and allocator behavior.';
  const scalingReport = {
    generatedAt,
    redisUrl,
    redisImage: 'redis:7.4-alpine',
    keyCount: KEY_COUNT,
    entrySizes: sizes,
    payload: { textLength: TEXT.length, fields: 5, trimming: 'exact MAXLEN matching each measured retention size' },
    samples,
    caveat,
  };

  const twenty = samples.find((sample) => sample.entriesPerKey === 20) || samples[0];
  const legacyReport = {
    generatedAt,
    redisUrl,
    redisImage: 'redis:7.4-alpine',
    keyCount: KEY_COUNT,
    entriesPerKey: twenty.entriesPerKey,
    payload: { textLength: TEXT.length, fields: 5, trimming: `exact MAXLEN ${twenty.entriesPerKey}` },
    memoryUsageBytes: {
      min: twenty.memoryUsageBytes.min,
      median: twenty.memoryUsageBytes.median,
      max: twenty.memoryUsageBytes.max,
      averagePer20EntryStream: twenty.memoryUsageBytes.averagePerStream,
    },
    usedMemoryDeltaBytesPerKey: twenty.usedMemoryDeltaBytesPerKey,
    projectionFor10000Targets: twenty.projectionFor10000Targets,
    caveat,
  };

  fs.mkdirSync(RESULTS, { recursive: true });
  const scalingOut = path.join(RESULTS, 'retention-scaling.json');
  const legacyOut = path.join(RESULTS, 'retention-memory.json');
  fs.writeFileSync(scalingOut, `${JSON.stringify(scalingReport, null, 2)}\n`);
  fs.writeFileSync(legacyOut, `${JSON.stringify(legacyReport, null, 2)}\n`);
  const summary = samples.map((sample) => `${sample.entriesPerKey}:${sample.memoryUsageBytes.averagePerStream}B`).join(', ');
  console.log(`retention memory scaling (${summary}) across ${KEY_COUNT} streams per size; wrote ${scalingOut} and ${legacyOut}`);
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exitCode = 1;
});
