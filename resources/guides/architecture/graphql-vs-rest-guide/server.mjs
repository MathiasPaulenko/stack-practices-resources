import { ApolloServer } from '@apollo/server';
import { startStandaloneServer } from '@apollo/server/standalone';
import { createApi } from './api.mjs';
import { buildSchema } from './schema.mjs';
import { createNaiveResolvers, createBatchedResolvers, createLoaders } from './resolvers.mjs';

export async function startGraphql({ batched = true, port = 4000, restBase } = {}) {
  const apiClient = createApi(restBase);
  const resolvers = batched ? createBatchedResolvers(apiClient) : createNaiveResolvers(apiClient);
  const server = new ApolloServer({ schema: buildSchema(resolvers) });
  const { url } = await startStandaloneServer(server, {
    listen: { port },
    context: async () => ({ loaders: createLoaders(apiClient) }),
  });
  return { server, url };
}
