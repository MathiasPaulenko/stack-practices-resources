import { createHash } from 'node:crypto';

export function sha256Query(query) {
  return createHash('sha256').update(query).digest('hex');
}

export function persistedQueryExtension(sha256Hash) {
  return {
    persistedQuery: {
      version: 1,
      sha256Hash,
    },
  };
}

export function buildPersistedGetUrl(baseUrl, sha256Hash, variables = {}) {
  const url = new URL(baseUrl);
  url.searchParams.set('extensions', JSON.stringify(persistedQueryExtension(sha256Hash)));
  url.searchParams.set('variables', JSON.stringify(variables));
  return url.toString();
}

export async function executePersistedGet(baseUrl, sha256Hash, variables = {}) {
  const started = performance.now();
  const url = buildPersistedGetUrl(baseUrl, sha256Hash, variables);
  const response = await fetch(url, {
    headers: { 'apollo-require-preflight': 'true' },
  });
  const latencyMs = performance.now() - started;
  return {
    status: response.status,
    latencyMs,
    url,
    body: await response.json(),
    headers: response.headers,
  };
}

export async function registerPersistedQuery(baseUrl, query, variables = {}) {
  const sha256Hash = sha256Query(query);
  const started = performance.now();
  const response = await fetch(baseUrl, {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({
      query,
      variables,
      extensions: persistedQueryExtension(sha256Hash),
    }),
  });
  const latencyMs = performance.now() - started;
  return {
    sha256Hash,
    status: response.status,
    latencyMs,
    body: await response.json(),
    headers: response.headers,
  };
}
