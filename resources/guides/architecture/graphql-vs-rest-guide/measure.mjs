import { createHash } from 'node:crypto';
import { createRequire } from 'node:module';
import { startRestServer, resetStats, stats } from './rest-server.mjs';
import { startGraphql } from './server.mjs';

export const SCREEN_QUERY = `query FeedScreen($limit: Int!) {
  posts(limit: $limit) {
    title
    createdAt
    author {
      name
    }
  }
}`;

const VARIABLES = { limit: 10 };
const require = createRequire(import.meta.url);
const installedVersion = (name) => require(`./node_modules/${name}/package.json`).version;
const bytes = (value) => Buffer.byteLength(value);

async function fetchWithMetrics(url, options = {}) {
  const parsed = new URL(url);
  const target = `${parsed.pathname}${parsed.search}`;
  const response = await fetch(url, options);
  const text = await response.text();
  let json = null;
  try {
    json = JSON.parse(text);
  } catch {
    // The fixture only returns JSON; keeping the parse local avoids hiding a bad response.
  }
  return {
    status: response.status,
    json,
    method: options.method ?? 'GET',
    target,
    requestBytes: bytes(target) + (options.body ? bytes(options.body) : 0),
    responseBytes: bytes(text),
  };
}

function graphQlBody(extra = {}) {
  return JSON.stringify({
    operationName: 'FeedScreen',
    query: SCREEN_QUERY,
    variables: VARIABLES,
    ...extra,
  });
}

async function measureRestOrchestration(restBase) {
  let browserRequests = 0;
  let browserRequestBytes = 0;
  let responseBytes = 0;

  const get = async (path) => {
    const measured = await fetchWithMetrics(`${restBase}${path}`);
    browserRequests += 1;
    browserRequestBytes += measured.requestBytes;
    responseBytes += measured.responseBytes;
    return measured.json;
  };

  const posts = await get('/posts?limit=10');
  for (const post of posts) {
    await get(`/users/${post.authorId}`);
  }

  return {
    id: 'rest-resource-orchestration',
    label: 'REST resource endpoints orchestrated by the client',
    method: 'GET',
    browserRequests,
    downstreamRestRequests: 0,
    browserRequestBytes,
    responseBytes,
    postsRendered: posts.length,
  };
}

async function measureGraphqlProxy({ restBase, graphqlPort, batched, id, label }) {
  const gql = await startGraphql({ batched, port: graphqlPort, restBase });
  try {
    resetStats();
    const body = graphQlBody();
    const measured = await fetchWithMetrics(`http://localhost:${graphqlPort}/`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body,
    });
    if (measured.json?.errors) {
      throw new Error(`GraphQL measurement failed: ${JSON.stringify(measured.json.errors)}`);
    }
    return {
      id,
      label,
      method: 'POST',
      browserRequests: 1,
      downstreamRestRequests: stats.requests,
      downstreamPaths: [...stats.paths],
      browserRequestBytes: measured.requestBytes,
      responseBytes: measured.responseBytes,
      postsRendered: measured.json.data.posts.length,
    };
  } finally {
    await gql.server.stop();
  }
}

function persistedQueryParts() {
  const hash = createHash('sha256').update(SCREEN_QUERY).digest('hex');
  const extensions = {
    persistedQuery: {
      version: 1,
      sha256Hash: hash,
    },
  };
  return { hash, extensions };
}

async function measurePersistedRepeat({ restBase, graphqlPort }) {
  const gql = await startGraphql({ batched: true, port: graphqlPort, restBase });
  try {
    const { hash, extensions } = persistedQueryParts();
    const params = new URLSearchParams({
      operationName: 'FeedScreen',
      variables: JSON.stringify(VARIABLES),
      extensions: JSON.stringify(extensions),
    });
    const base = `http://localhost:${graphqlPort}/`;
    const hitUrl = `${base}?${params.toString()}`;

    const apqGetOptions = {
      headers: { 'x-apollo-operation-name': 'FeedScreen' },
    };
    const miss = await fetchWithMetrics(hitUrl, apqGetOptions);
    const registrationBody = graphQlBody({ extensions });
    const registration = await fetchWithMetrics(base, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: registrationBody,
    });

    resetStats();
    const hit = await fetchWithMetrics(hitUrl, apqGetOptions);
    if (hit.json?.errors) {
      throw new Error(`Persisted query hit failed: ${JSON.stringify(hit.json.errors)}`);
    }

    return {
      arm: {
        id: 'graphql-batched-persisted-repeat',
        label: 'Batched GraphQL repeated through a persisted-query GET',
        method: 'GET',
        browserRequests: 1,
        downstreamRestRequests: stats.requests,
        downstreamPaths: [...stats.paths],
        browserRequestBytes: hit.requestBytes,
        responseBytes: hit.responseBytes,
        postsRendered: hit.json.data.posts.length,
      },
      apq: {
        hash,
        missCode: miss.json?.errors?.[0]?.extensions?.code,
        registrationStatus: registration.status,
        hitStatus: hit.status,
        hitMethod: hit.method,
        queryTextBytes: bytes(SCREEN_QUERY),
        registrationBodyBytes: bytes(registrationBody),
        hitRequestBytes: hit.requestBytes,
        hitTarget: hit.target,
      },
    };
  } finally {
    await gql.server.stop();
  }
}

function methodology() {
  return {
    generatedAt: new Date().toISOString(),
    scenario: 'A feed screen renders 10 posts. Each post has a distinct author. The client asks only for post title, createdAt, and author name.',
    byteAccounting: 'browserRequestBytes are the request target plus request body bytes, excluding headers. responseBytes are exact JSON response body bytes. GET requests have no body.',
    versions: {
      node: process.version,
      '@apollo/server': installedVersion('@apollo/server'),
      '@graphql-tools/schema': installedVersion('@graphql-tools/schema'),
      dataloader: installedVersion('dataloader'),
      graphql: installedVersion('graphql'),
    },
  };
}

export async function measureExperiment({ restPort = 4001, graphqlPort = 4000 } = {}) {
  const rest = await startRestServer(restPort);
  const restBase = `http://localhost:${restPort}`;
  try {
    const restArm = await measureRestOrchestration(restBase);
    const naiveArm = await measureGraphqlProxy({
      restBase,
      graphqlPort,
      batched: false,
      id: 'graphql-naive-proxy',
      label: 'GraphQL proxy with naive resolvers',
    });
    const batchedArm = await measureGraphqlProxy({
      restBase,
      graphqlPort,
      batched: true,
      id: 'graphql-batched-proxy',
      label: 'GraphQL proxy with request-scoped DataLoader',
    });
    const persisted = await measurePersistedRepeat({ restBase, graphqlPort });

    return {
      methodology: methodology(),
      query: SCREEN_QUERY,
      variables: VARIABLES,
      arms: [restArm, naiveArm, batchedArm, persisted.arm],
      apq: persisted.apq,
    };
  } finally {
    rest.close();
  }
}
