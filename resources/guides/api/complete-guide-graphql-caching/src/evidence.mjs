import { executePersistedGet, registerPersistedQuery, sha256Query } from './apq.mjs';

export const CATALOG_QUERY = `
  query Catalog($first: Int!, $locale: String!) {
    products(first: $first, locale: $locale) {
      id
      name
      price
      category { id name }
    }
  }
`;

export const VIEWER_QUERY = `
  query Viewer {
    viewer {
      id
      name
      tier
      tenant
      locale
    }
  }
`;

const STATS_QUERY = `
  query LabStats {
    labStats {
      dbQueries
      cacheHits
      cacheMisses
      dataVersion
      invalidationMode
      operationCacheMode
    }
  }
`;

export function countCacheKeyVariants(sequence) {
  return new Set(sequence.map((item) => `${item.locale}:${item.first}`)).size;
}

export function createVariantSequence() {
  return [
    { locale: 'en', first: 5 },
    { locale: 'es', first: 5 },
    { locale: 'en', first: 3 },
    { locale: 'es', first: 3 },
    { locale: 'en', first: 5 },
    { locale: 'es', first: 5 },
    { locale: 'en', first: 3 },
    { locale: 'es', first: 3 },
    { locale: 'en', first: 5 },
    { locale: 'es', first: 5 },
    { locale: 'en', first: 5 },
    { locale: 'en', first: 3 },
  ];
}

export async function postGraphql(baseUrl, query, variables = {}, headers = {}) {
  const started = performance.now();
  const response = await fetch(baseUrl, {
    method: 'POST',
    headers: {
      'content-type': 'application/json',
      ...headers,
    },
    body: JSON.stringify({ query, variables }),
  });
  const latencyMs = performance.now() - started;
  const body = await response.json();
  return {
    status: response.status,
    latencyMs,
    body,
    headers: response.headers,
  };
}

async function mutate(baseUrl, query, variables = {}) {
  const result = await postGraphql(baseUrl, query, variables);
  if (result.body.errors) {
    throw new Error(result.body.errors.map((error) => error.message).join('; '));
  }
  return result.body.data;
}

async function getStats(baseUrl) {
  const result = await postGraphql(baseUrl, STATS_QUERY);
  if (result.body.errors) {
    throw new Error(result.body.errors.map((error) => error.message).join('; '));
  }
  return result.body.data.labStats;
}

function percentile(values, percentileRank) {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((a, b) => a - b);
  const index = Math.min(sorted.length - 1, Math.ceil((percentileRank / 100) * sorted.length) - 1);
  return Number(sorted[index].toFixed(2));
}

export async function prepareLab(baseUrl, { invalidationMode = 'event', operationCacheMode = 'off', catalogDelayMs = 0 } = {}) {
  await mutate(baseUrl, 'mutation { flushLabCache }');
  await mutate(baseUrl, 'mutation { resetLab }');
  await mutate(baseUrl, `
    mutation Configure($invalidationMode: String!, $operationCacheMode: String!, $catalogDelayMs: Int) {
      configureLab(invalidationMode: $invalidationMode, operationCacheMode: $operationCacheMode, catalogDelayMs: $catalogDelayMs)
    }
  `, { invalidationMode, operationCacheMode, catalogDelayMs });
}

export async function measureDirectArm({ id, baseUrl }) {
  await prepareLab(baseUrl);
  const sequence = createVariantSequence();
  const requests = [];
  let originFreeResponses = 0;
  let previousStats = await getStats(baseUrl);

  for (const variables of sequence) {
    const result = await postGraphql(baseUrl, CATALOG_QUERY, variables);
    const stats = await getStats(baseUrl);
    const dbQueriesForRequest = stats.dbQueries - previousStats.dbQueries;
    if (dbQueriesForRequest === 0) {
      originFreeResponses += 1;
    }
    requests.push({
      variables,
      status: result.status,
      latencyMs: Number(result.latencyMs.toFixed(2)),
      dbQueries: dbQueriesForRequest,
      errors: result.body.errors?.map((error) => error.message) ?? [],
    });
    previousStats = stats;
  }

  const finalStats = await getStats(baseUrl);
  const latencies = requests.map((request) => request.latencyMs);
  return {
    id,
    baseUrl,
    requests,
    dbQueries: finalStats.dbQueries,
    cacheHits: finalStats.cacheHits,
    cacheMisses: finalStats.cacheMisses,
    hitRatio: finalStats.cacheHits / Math.max(1, finalStats.cacheHits + finalStats.cacheMisses),
    originFreeResponses,
    cacheKeyVariants: countCacheKeyVariants(sequence),
    latencyMs: {
      p50: percentile(latencies, 50),
      p95: percentile(latencies, 95),
    },
    errors: requests.flatMap((request) => request.errors),
  };
}

function incrementTransportStatus(counter, rawStatus) {
  const status = (rawStatus ?? '').trim().toLowerCase();
  if (status === 'hit') counter.hit += 1;
  else if (status === 'miss') counter.miss += 1;
  else if (status === 'expired') counter.expired += 1;
  else if (status) counter.other += 1;
}

export async function measureEdgeArm({ id, edgeUrl, originUrl }) {
  await prepareLab(originUrl);
  await registerPersistedQuery(edgeUrl, CATALOG_QUERY, createVariantSequence()[0]);
  await mutate(originUrl, 'mutation { flushLabCache }');
  await mutate(originUrl, 'mutation { resetLab }');

  const persistedQueryHash = sha256Query(CATALOG_QUERY);
  const sequence = createVariantSequence();
  const requests = [];
  const transportCache = { hit: 0, miss: 0, expired: 0, other: 0 };
  let originFreeResponses = 0;
  let previousStats = await getStats(originUrl);

  for (const variables of sequence) {
    const result = await executePersistedGet(edgeUrl, persistedQueryHash, variables);
    const stats = await getStats(originUrl);
    const dbQueriesForRequest = stats.dbQueries - previousStats.dbQueries;
    if (dbQueriesForRequest === 0) {
      originFreeResponses += 1;
    }
    incrementTransportStatus(transportCache, result.headers.get('x-graphql-edge-cache'));
    requests.push({
      variables,
      status: result.status,
      latencyMs: Number(result.latencyMs.toFixed(2)),
      dbQueries: dbQueriesForRequest,
      url: result.url,
      cacheControl: result.headers.get('cache-control') ?? '',
      vary: result.headers.get('vary') ?? '',
      edgeCache: result.headers.get('x-graphql-edge-cache') ?? '',
      errors: result.body.errors?.map((error) => error.message) ?? [],
    });
    previousStats = stats;
  }

  const finalStats = await getStats(originUrl);
  const latencies = requests.map((request) => request.latencyMs);
  return {
    id,
    edgeUrl,
    originUrl,
    persistedQueryHash,
    requests,
    transportCache,
    dbQueries: finalStats.dbQueries,
    cacheHits: finalStats.cacheHits,
    cacheMisses: finalStats.cacheMisses,
    hitRatio: finalStats.cacheHits / Math.max(1, finalStats.cacheHits + finalStats.cacheMisses),
    originFreeResponses,
    cacheKeyVariants: countCacheKeyVariants(sequence),
    latencyMs: {
      p50: percentile(latencies, 50),
      p95: percentile(latencies, 95),
    },
    errors: requests.flatMap((request) => request.errors),
  };
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function firstProductPrice(body) {
  return body.data?.products?.[0]?.price ?? null;
}

function summarizeLayer(samples, layer) {
  const freshSample = samples.find((sample) => sample[layer].fresh);
  const staleSamples = samples.filter((sample) => !sample[layer].fresh);
  return {
    freshAtMs: freshSample ? freshSample.elapsedMs : null,
    staleSamples: staleSamples.length,
    samples: samples.length,
  };
}

export function summarizeInvalidationSamples(samples) {
  return {
    server: summarizeLayer(samples, 'server'),
    edge: summarizeLayer(samples, 'edge'),
  };
}

async function readEdgeCatalog(edgeUrl, persistedQueryHash, variables) {
  const result = await executePersistedGet(edgeUrl, persistedQueryHash, variables);
  return {
    price: firstProductPrice(result.body),
    fresh: firstProductPrice(result.body) === 101,
    status: result.status,
    edgeCache: result.headers.get('x-graphql-edge-cache') ?? '',
    errors: result.body.errors?.map((error) => error.message) ?? [],
  };
}

async function readDirectCatalog(originUrl, variables) {
  const result = await postGraphql(originUrl, CATALOG_QUERY, variables);
  return {
    price: firstProductPrice(result.body),
    fresh: firstProductPrice(result.body) === 101,
    status: result.status,
    errors: result.body.errors?.map((error) => error.message) ?? [],
  };
}

export function invalidationSampleTicks(durationMs, intervalMs) {
  const count = Math.floor(durationMs / intervalMs) + 1;
  return Array.from({ length: count }, (_, index) => index * intervalMs);
}

export async function measureInvalidationExperiment({
  originUrl,
  edgeUrl,
  durationMs = 5200,
  intervalMs = 100,
}) {
  await registerPersistedQuery(edgeUrl, CATALOG_QUERY, { first: 5, locale: 'en' });
  const persistedQueryHash = sha256Query(CATALOG_QUERY);
  const strategyVariables = {
    ttl: { first: 5, locale: 'en' },
    event: { first: 5, locale: 'es' },
    versioned: { first: 3, locale: 'en' },
  };
  const strategies = [];
  const errors = [];

  for (const strategy of ['ttl', 'event', 'versioned']) {
    const variables = strategyVariables[strategy];
    await prepareLab(originUrl, { invalidationMode: strategy, operationCacheMode: 'off' });
    await readDirectCatalog(originUrl, variables);
    await readEdgeCatalog(edgeUrl, persistedQueryHash, variables);

    const started = performance.now();
    await mutate(originUrl, 'mutation { updateProductPrice(id: "1", price: 101) { id price } }');
    const samples = [];

    for (const tick of invalidationSampleTicks(durationMs, intervalMs)) {
      const waitMs = started + tick - performance.now();
      if (waitMs > 0) {
        await sleep(waitMs);
      }
      const elapsedMs = Math.round(performance.now() - started);
      const server = await readDirectCatalog(originUrl, variables);
      const edge = await readEdgeCatalog(edgeUrl, persistedQueryHash, variables);
      samples.push({ elapsedMs, server, edge });
      errors.push(...server.errors, ...edge.errors);
    }

    strategies.push({
      id: strategy,
      variables,
      samples,
      summary: summarizeInvalidationSamples(samples),
    });
  }

  return { strategies, errors };
}

async function measureStampedeBurst({ originUrl, edgeUrl, concurrency, variables }) {
  const persistedQueryHash = sha256Query(CATALOG_QUERY);
  const before = await getStats(originUrl);
  const started = performance.now();
  const responses = await Promise.all(
    Array.from({ length: concurrency }, () => executePersistedGet(edgeUrl, persistedQueryHash, variables)),
  );
  const durationMs = Number((performance.now() - started).toFixed(2));
  const after = await getStats(originUrl);
  const transportCache = { hit: 0, miss: 0, expired: 0, other: 0 };
  const requests = responses.map((result, index) => {
    incrementTransportStatus(transportCache, result.headers.get('x-graphql-edge-cache'));
    return {
      index: index + 1,
      status: result.status,
      latencyMs: Number(result.latencyMs.toFixed(2)),
      edgeCache: result.headers.get('x-graphql-edge-cache') ?? '',
      errors: result.body.errors?.map((error) => error.message) ?? [],
    };
  });

  return {
    variables,
    concurrency,
    durationMs,
    dbQueriesDelta: after.dbQueries - before.dbQueries,
    transportCache,
    requests,
    errors: requests.flatMap((request) => request.errors),
  };
}

export async function measureStampedeExperiment({
  originUrl,
  edgeUrl,
  edgeNolockUrl,
  concurrency = 12,
  catalogDelayMs = 50,
}) {
  const variables = { first: 6, locale: 'es' };
  const specs = [
    { id: 'lock-on', url: edgeUrl },
    { id: 'lock-off', url: edgeNolockUrl ?? edgeUrl },
  ];
  const arms = [];
  for (const spec of specs) {
    await registerPersistedQuery(spec.url, CATALOG_QUERY, variables);
    await prepareLab(originUrl, { invalidationMode: 'event', operationCacheMode: 'off', catalogDelayMs });
    const burst = await measureStampedeBurst({
      originUrl,
      edgeUrl: spec.url,
      concurrency,
      variables,
    });
    arms.push({ id: spec.id, ...burst });
  }

  return {
    id: 'stampede-collapse',
    concurrency,
    arms,
    errors: arms.flatMap((arm) => arm.errors),
  };
}

export async function measureSecurityExperiment({ baseUrl }) {
  async function runAs(mode) {
    await prepareLab(baseUrl, { invalidationMode: 'event', operationCacheMode: mode });
    const first = await postGraphql(baseUrl, VIEWER_QUERY, {}, { authorization: 'Bearer user-alice' });
    const second = await postGraphql(baseUrl, VIEWER_QUERY, {}, { authorization: 'Bearer user-bob' });
    const keysResult = await postGraphql(baseUrl, 'query { operationCacheKeys }');
    return {
      firstUserSaw: first.body.data?.viewer?.name,
      secondUserSaw: second.body.data?.viewer?.name,
      keys: keysResult.body.data?.operationCacheKeys ?? [],
      firstStatus: first.status,
      secondStatus: second.status,
    };
  }

  const vulnerable = await runAs('vulnerable');
  const correct = await runAs('correct');
  return {
    vulnerable: {
      ...vulnerable,
      crossUserLeak: vulnerable.firstUserSaw === 'Alice' && vulnerable.secondUserSaw === 'Alice',
    },
    correct: {
      ...correct,
      correctedIsolation: correct.firstUserSaw === 'Alice' && correct.secondUserSaw === 'Bob',
    },
    correctedKeyShape: correct.keys[0] ?? '',
  };
}
