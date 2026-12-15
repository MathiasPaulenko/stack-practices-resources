const fs = require('fs');
const path = require('path');
const Redis = require('ioredis');

const ROOT = path.resolve(__dirname, '..');
const RESULTS = path.join(ROOT, 'results');
const REDIS_URL = process.env.REDIS_URL || 'redis://127.0.0.1:16379';
const KEY_COUNT = Number(process.env.RETENTION_KEYS || 100);
const ENTRIES_PER_KEY = Number(process.env.RETENTION_ENTRIES || 20);

function argValue(name, fallback) {
  const prefix = `--${name}=`;
  const found = process.argv.slice(2).find((arg) => arg.startsWith(prefix));
  return found ? found.slice(prefix.length) : fallback;
}

async function usedMemory(redis) {
  const info = await redis.info('memory');
  const match = info.match(/used_memory:(\d+)/);
  return Number(match[1]);
}

async function main() {
  const runId = new Date().toISOString().replace(/[-:T.Z]/g, '').slice(0, 14);
  const prefix = `notifications:room:retention-${runId}`;
  const redis = new Redis(argValue('redis-url', REDIS_URL));
  const keys = Array.from({ length: KEY_COUNT }, (_, index) => `${prefix}-${index}`);
  const text = 'order 12345 shipped from warehouse east';
  const sizes = [];
  let before;
  let after;

  try {
    before = await usedMemory(redis);
    for (const key of keys) {
      const pipeline = redis.pipeline();
      for (let index = 0; index < ENTRIES_PER_KEY; index += 1) {
        pipeline.xadd(
          key,
          'MAXLEN', String(ENTRIES_PER_KEY),
          '*',
          'target', `room:retention-${index}`,
          'kind', 'info',
          'text', text,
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
    await redis.quit().catch(() => {});
  }

  sizes.sort((a, b) => a - b);
  const totalUsage = sizes.reduce((sum, value) => sum + value, 0);
  const averageUsage = totalUsage / sizes.length;
  const memoryDeltaPerKey = after - before > 0 ? (after - before) / sizes.length : null;
  const report = {
    generatedAt: new Date().toISOString(),
    redisUrl: argValue('redis-url', REDIS_URL).replace(/\/\/.*@/, '//<redacted>@'),
    redisImage: 'redis:7.4-alpine',
    keyCount: sizes.length,
    entriesPerKey: ENTRIES_PER_KEY,
    payload: { textLength: text.length, fields: 5, trimming: `exact MAXLEN ${ENTRIES_PER_KEY}` },
    memoryUsageBytes: {
      min: sizes[0],
      median: sizes[Math.floor(sizes.length / 2)],
      max: sizes[sizes.length - 1],
      averagePer20EntryStream: Math.round(averageUsage),
    },
    usedMemoryDeltaBytesPerKey: memoryDeltaPerKey === null ? null : Math.round(memoryDeltaPerKey),
    projectionFor10000Targets: {
      usingMemoryUsageBytes: Math.round(averageUsage * 10_000),
      usingMemoryUsageMiB: Number(((averageUsage * 10_000) / 1024 / 1024).toFixed(1)),
    },
    caveat: 'MEMORY USAGE measures the Redis object, not key-space overhead or allocator fragmentation; the used-memory delta is included as a second noisy signal.',
  };
  fs.mkdirSync(RESULTS, { recursive: true });
  const out = path.join(RESULTS, 'retention-memory.json');
  fs.writeFileSync(out, `${JSON.stringify(report, null, 2)}\n`);
  console.log(`retention memory: median ${report.memoryUsageBytes.median} bytes per ${ENTRIES_PER_KEY}-entry stream across ${sizes.length} streams; wrote ${out}`);
}

main().catch((error) => {
  console.error(error.stack || error.message);
  process.exitCode = 1;
});
