import { afterEach, describe, expect, it } from 'vitest';
import { createLabServer } from '../src/server.mjs';

const CATALOG_QUERY = `query CatalogScreen($first: Int!, $locale: String!) {
  products(first: $first, locale: $locale) {
    id
    name
    price
    category { id name }
  }
}`;

const VIEWER_QUERY = `query AccountWidget {
  viewer { id name tier tenant locale }
}`;

const running = [];
let nextPort = 4620;

async function startLab(options = {}) {
  const lab = await createLabServer({ port: nextPort++, ...options });
  running.push(lab);
  return lab;
}

afterEach(async () => {
  await Promise.all(running.splice(0).map(async (lab) => {
    await lab.server.stop();
    await lab.close?.();
  }));
});

async function graphql(port, query, { variables, authorization } = {}) {
  const response = await fetch(`http://localhost:${port}/`, {
    method: 'POST',
    headers: {
      'content-type': 'application/json',
      ...(authorization ? { authorization } : {}),
    },
    body: JSON.stringify({ query, variables }),
  });
  const json = await response.json();
  return { response, json };
}

async function catalog(port, variables = { first: 5, locale: 'en' }) {
  return graphql(port, CATALOG_QUERY, { variables });
}

async function stats(port) {
  const { json } = await graphql(port, `{ labStats { dbQueries cacheHits cacheMisses dataVersion invalidationMode operationCacheMode } }`);
  return json.data.labStats;
}

async function configure(port, invalidationMode, operationCacheMode) {
  const { json } = await graphql(port, `mutation ConfigureLab($invalidationMode: String!, $operationCacheMode: String!) {
    configureLab(invalidationMode: $invalidationMode, operationCacheMode: $operationCacheMode)
  }`, { variables: { invalidationMode, operationCacheMode } });
  expect(json.errors).toBeUndefined();
}

describe('GraphQL caching lab server', () => {
  it('emits a shareable short-lived cache policy for the public catalog and no-store for viewer data', async () => {
    const lab = await startLab({ cacheMode: 'dataloader' });

    const publicResult = await catalog(lab.port);
    expect(publicResult.json.errors).toBeUndefined();
    expect(publicResult.response.headers.get('cache-control')).toContain('max-age=2');
    expect(publicResult.response.headers.get('cache-control')).toContain('public');

    const viewerResult = await graphql(lab.port, VIEWER_QUERY, { authorization: 'Bearer user-alice' });
    expect(viewerResult.json.errors).toBeUndefined();
    expect(viewerResult.response.headers.get('cache-control')).toContain('no-store');
    expect(viewerResult.response.headers.get('vary')).toContain('Authorization');
  });

  it('naive category resolution costs one list query plus one query per product', async () => {
    const lab = await startLab({ cacheMode: 'none' });
    await catalog(lab.port);
    expect((await stats(lab.port)).dbQueries).toBe(6);
  });

  it('request-scoped DataLoader batches categories but does not cache across operations', async () => {
    const lab = await startLab({ cacheMode: 'dataloader' });
    await catalog(lab.port);
    await catalog(lab.port);
    expect((await stats(lab.port)).dbQueries).toBe(4);
  });

  it('Redis-backed caching reuses product and category entities across repeated operations', async () => {
    const lab = await startLab({ cacheMode: 'redis' });
    await configure(lab.port, 'event', 'off');
    await catalog(lab.port);
    await catalog(lab.port);
    const snapshot = await stats(lab.port);
    expect(snapshot.dbQueries).toBe(2);
    expect(snapshot.cacheHits).toBeGreaterThanOrEqual(1);
  });

  it('a context-free operation cache key serves one user response to another user', async () => {
    const lab = await startLab({ cacheMode: 'redis' });
    await configure(lab.port, 'event', 'vulnerable');

    const alice = await graphql(lab.port, VIEWER_QUERY, { authorization: 'Bearer user-alice' });
    const bob = await graphql(lab.port, VIEWER_QUERY, { authorization: 'Bearer user-bob' });

    expect(alice.json.data.viewer.name).toBe('Alice');
    expect(bob.json.data.viewer.name).toBe('Alice');
  });

  it('a corrected operation cache key isolates users without exposing credentials in the key', async () => {
    const lab = await startLab({ cacheMode: 'redis' });
    await configure(lab.port, 'event', 'correct');

    await graphql(lab.port, VIEWER_QUERY, { authorization: 'Bearer user-alice' });
    const bob = await graphql(lab.port, VIEWER_QUERY, { authorization: 'Bearer user-bob' });

    expect(bob.json.data.viewer.name).toBe('Bob');
    expect(lab.state.operationCacheKeys()[0]).toMatch(/^op:v1:[a-f0-9]{64}$/);
    expect(lab.state.operationCacheKeys()[0]).not.toContain('user-alice');
  });

  it('versioned invalidation makes the next read fresh and increments the data version', async () => {
    const lab = await startLab({ cacheMode: 'redis' });
    await configure(lab.port, 'versioned', 'off');
    const before = await catalog(lab.port);
    expect(before.json.data.products[0].price).toBe(79);

    const mutation = await graphql(lab.port, `mutation UpdatePrice {
      updateProductPrice(id: "1", price: 89) { id price }
    }`);
    expect(mutation.json.errors).toBeUndefined();

    const after = await catalog(lab.port);
    expect(after.json.data.products[0].price).toBe(89);
    expect((await stats(lab.port)).dataVersion).toBe(2);
  });
});
