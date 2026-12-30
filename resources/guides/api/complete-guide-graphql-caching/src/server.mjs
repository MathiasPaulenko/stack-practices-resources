import { ApolloServer } from '@apollo/server';
import { startStandaloneServer } from '@apollo/server/standalone';
import { createClient } from 'redis';
import { createCatalogData, createLabState } from './data.mjs';
import { RedisCache, createMemoryRedis } from './redis-cache.mjs';
import { createLoaders, createResolvers } from './resolvers.mjs';
import { buildSchema } from './schema.mjs';

function headerValue(req, name) {
  if (!req?.headers) return undefined;
  if (typeof req.headers.get === 'function') {
    return req.headers.get(name) ?? undefined;
  }
  return req.headers[name] ?? req.headers[name.toLowerCase()];
}

function userFromAuthorization(authorization, db) {
  if (!authorization?.startsWith('Bearer ')) {
    return null;
  }
  return db.getUser(authorization.slice('Bearer '.length));
}

const varyAuthorizationPlugin = {
  async requestDidStart() {
    return {
      async willSendResponse({ response, contextValue }) {
        if (contextValue?.user && response.http) {
          response.http.headers.set('Vary', 'Authorization');
        }
      },
    };
  },
};

export async function createNodeRedisClient(url) {
  const client = createClient({ url });
  client.on('error', (error) => {
    throw error;
  });
  await client.connect();
  return client;
}

export async function createLabServer({ port = 4000, cacheMode = 'dataloader', redisClient } = {}) {
  if (!['none', 'dataloader', 'redis'].includes(cacheMode)) {
    throw new Error(`Unknown cache mode ${cacheMode}`);
  }

  const state = createLabState();
  state.operationCacheKeys = () => [...state.operationKeys];
  const db = createCatalogData(state);
  const client = redisClient ?? createMemoryRedis();
  const cache = new RedisCache(client, state);
  const resolvers = createResolvers({ db, cache, state, cacheMode });
  const server = new ApolloServer({
    schema: buildSchema(resolvers),
    plugins: [varyAuthorizationPlugin],
  });

  const { url } = await startStandaloneServer(server, {
    listen: { port },
    context: async ({ req }) => ({
      user: userFromAuthorization(headerValue(req, 'authorization'), db),
      loaders: createLoaders({ db, cache, state, cacheMode }),
    }),
  });

  return {
    server,
    url,
    port,
    state,
    db,
    cache,
    operationCacheKeys: () => [...state.operationKeys],
    close: () => cache.close(),
  };
}
