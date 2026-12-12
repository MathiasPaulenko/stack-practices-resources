import DataLoader from 'dataloader';
import { api } from './api.mjs';

// Phase 1 resolvers: every relationship fetches REST one parent at a time.
// A query for 10 posts with authors costs 1 + 10 REST calls.
export const createNaiveResolvers = (apiClient = api) => ({
  Query: {
    posts: (_, { limit = 10 }) => apiClient.get(`/posts?limit=${limit}`),
    post: (_, { id }) => apiClient.get(`/posts/${id}`),
  },
  Post: {
    author: (post) => apiClient.get(`/users/${post.authorId}`),
    comments: (post) => apiClient.get(`/posts/${post.id}/comments`),
  },
});

export const naiveResolvers = createNaiveResolvers();

// Phase 2 resolvers: the authorLoader collapses all author fetches in one
// tick into a single /users?ids=... call. Same query costs 2 REST calls.
// Loaders are created per GraphQL request because each loader is also a cache.
export function createLoaders(apiClient = api) {
  return {
    author: new DataLoader(async (authorIds) => {
      const users = await apiClient.get(`/users?ids=${authorIds.join(',')}`);
      return authorIds.map((id) => users.find((u) => u.id === id));
    }),
  };
}

export function createBatchedResolvers(apiClient = api) {
  const naive = createNaiveResolvers(apiClient);
  return {
    Query: naive.Query,
    Post: {
      author: (post, _args, context) => context.loaders.author.load(post.authorId),
      comments: naive.Post.comments,
    },
  };
}

export function batchedResolvers() {
  return createBatchedResolvers();
}
