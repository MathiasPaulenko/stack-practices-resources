import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { createClient } from 'redis';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  measureDirectArm,
  measureEdgeArm,
  measureInvalidationExperiment,
  measureSecurityExperiment,
  measureStampedeExperiment,
  postGraphql,
  VIEWER_QUERY,
} from '../src/evidence.mjs';
import { scanRedisKeys, summarizeRedisKeyspace } from '../src/keyspace.mjs';
import { buildEdgeTranscript, renderEdgeTranscript } from '../src/transcript.mjs';
import { invalidationToCsv, matrixToCsv, requestLogToCsv } from '../src/report.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const resultsDir = path.join(root, 'results');
const measuredAt = new Date().toISOString();

const urls = {
  none: process.env.NO_CACHE_URL ?? 'http://localhost:4100/',
  dataloader: process.env.DATALOADER_URL ?? 'http://localhost:4101/',
  redis: process.env.REDIS_APP_URL ?? 'http://localhost:4102/',
  edge: process.env.EDGE_URL ?? 'http://localhost:8080/',
  edgeNolock: process.env.EDGE_NOLOCK_URL ?? 'http://localhost:8081/',
};

const packageJson = JSON.parse(await readFile(path.join(root, 'package.json'), 'utf8'));
await mkdir(resultsDir, { recursive: true });

async function waitForHttp(name, url, attempts = 30) {
  for (let attempt = 0; attempt < attempts; attempt += 1) {
    try {
      await fetch(url);
      return;
    } catch {
      await new Promise((resolve) => setTimeout(resolve, 250));
    }
  }
  throw new Error(`${name} did not become ready at ${url}`);
}

await Promise.all(Object.entries(urls).map(([name, url]) => waitForHttp(name, url)));

const matrix = {
  measuredAt,
  methodology: {
    sequence: '12 catalog reads across four locale/first cache-key variants',
    requestCounts: { total: 12, variants: 4 },
    directTransport: 'POST /graphql',
    edgeTransport: 'GET /graphql with Apollo persisted-query extensions',
    catalogTtlSeconds: 2,
  },
  arms: [],
};

matrix.arms.push(await measureDirectArm({ id: 'no-cache', baseUrl: urls.none }));
matrix.arms.push(await measureDirectArm({ id: 'dataloader', baseUrl: urls.dataloader }));
matrix.arms.push(await measureDirectArm({ id: 'redis', baseUrl: urls.redis }));
matrix.arms.push(await measureEdgeArm({ id: 'edge-apq', edgeUrl: urls.edge, originUrl: urls.redis }));
const edgeArm = matrix.arms.at(-1);

const redisScanClient = createClient({ url: process.env.REDIS_SCAN_URL ?? 'redis://localhost:6379' });
await redisScanClient.connect();
let keyspace;
try {
  keyspace = summarizeRedisKeyspace(await scanRedisKeys(redisScanClient), measuredAt);
} finally {
  await redisScanClient.quit();
}

const viewerResponse = await postGraphql(urls.edge, VIEWER_QUERY, {}, { authorization: 'Bearer user-alice' });
const edgeTranscript = buildEdgeTranscript({
  measuredAt,
  arm: edgeArm,
  viewerPost: {
    status: viewerResponse.status,
    cacheControl: viewerResponse.headers.get('cache-control') ?? '',
    vary: viewerResponse.headers.get('vary') ?? '',
    edgeCache: viewerResponse.headers.get('x-graphql-edge-cache') ?? '',
    edgeCacheHeaderPresent: viewerResponse.headers.has('x-graphql-edge-cache'),
  },
});

const stampede = {
  measuredAt,
  methodology: {
    concurrency: 12,
    scenario: 'twelve concurrent identical persisted-query GETs against cold nginx keys, measured once through the proxy_cache_lock server and once through an identical server with the lock disabled',
    catalogDelayMs: 50,
    delayNote: 'the catalog list resolver sleeps a deliberate 50 ms per database call in this scenario so the concurrency window is observable at loopback speed; cache hits never touch the database and skip the delay',
    arms: {
      'lock-on': { variables: { first: 6, locale: 'es' }, proxyCacheLock: 'on' },
      'lock-off': { variables: { first: 6, locale: 'en' }, proxyCacheLock: 'off' },
    },
  },
  ...await measureStampedeExperiment({ originUrl: urls.redis, edgeUrl: urls.edge, edgeNolockUrl: urls.edgeNolock }),
};

const invalidation = {
  measuredAt,
  methodology: {
    mutation: 'updateProductPrice(id: 1, price: 101)',
    sampleIntervalMs: 100,
    durationMs: 5200,
    freshPredicate: 'first product price equals 101',
    layers: ['server Redis catalog cache sampled through direct POST', 'nginx HTTP cache sampled through persisted-query GET'],
  },
  ...await measureInvalidationExperiment({ originUrl: urls.redis, edgeUrl: urls.edge }),
};

const security = {
  measuredAt,
  methodology: {
    operation: 'viewer query with bearer tokens for user-alice and user-bob',
    vulnerableMode: 'operation result key excludes identity and tenant',
    correctedMode: 'operation result key includes opaque user id, tenant, and locale',
  },
  ...await measureSecurityExperiment({ baseUrl: urls.redis }),
};

const cacheKeyContract = {
  measuredAt,
  included: [
    'operation hash',
    'sorted variables',
    'operation name',
    'tenant',
    'locale',
    'private identity',
    'data version',
  ],
  excluded: [
    'passwords',
    'session tokens',
    'free-text search input',
    'wall-clock timestamps',
    'process or container identity',
  ],
};

const manifest = {
  measuredAt,
  host: {
    platform: os.platform(),
    release: os.release(),
    arch: os.arch(),
    cpus: os.cpus().length,
    memoryGb: Math.round(os.totalmem() / 1024 ** 3),
  },
  runtime: {
    node: process.version,
    npmDependencies: packageJson.dependencies,
  },
  dockerImages: {
    node: process.env.LAB_NODE_IMAGE ?? 'node:22.18.0-alpine',
    redis: 'redis:7.4.2-alpine',
    nginx: 'nginx:1.28.0-alpine',
  },
  commands: {
    reproduce: 'npm run evidence',
    measure: 'npm run measure',
    verify: 'npm run verify',
  },
};

await Promise.all([
  writeFile(path.join(resultsDir, 'cache-matrix.json'), `${JSON.stringify(matrix, null, 2)}\n`),
  writeFile(path.join(resultsDir, 'cache-matrix.csv'), matrixToCsv(matrix)),
  writeFile(path.join(resultsDir, 'request-log.csv'), requestLogToCsv(matrix)),
  writeFile(path.join(resultsDir, 'invalidation-timeline.json'), `${JSON.stringify(invalidation, null, 2)}\n`),
  writeFile(path.join(resultsDir, 'invalidation-timeline.csv'), invalidationToCsv(invalidation)),
  writeFile(path.join(resultsDir, 'security-isolation.json'), `${JSON.stringify(security, null, 2)}\n`),
  writeFile(path.join(resultsDir, 'redis-keyspace.json'), `${JSON.stringify(keyspace, null, 2)}\n`),
  writeFile(path.join(resultsDir, 'stampede-collapse.json'), `${JSON.stringify(stampede, null, 2)}\n`),
  writeFile(path.join(resultsDir, 'edge-http-transcript.json'), `${JSON.stringify(edgeTranscript, null, 2)}\n`),
  writeFile(path.join(resultsDir, 'edge-http-transcript.txt'), renderEdgeTranscript(edgeTranscript)),
  writeFile(path.join(resultsDir, 'cache-key-contract.json'), `${JSON.stringify(cacheKeyContract, null, 2)}\n`),
  writeFile(path.join(resultsDir, 'manifest.json'), `${JSON.stringify(manifest, null, 2)}\n`),
]);

console.log(`measured matrix arms=${matrix.arms.length} invalidationSamples=${invalidation.strategies.reduce((total, strategy) => total + strategy.samples.length, 0)}`);
