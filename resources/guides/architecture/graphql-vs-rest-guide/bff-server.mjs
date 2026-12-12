import { createServer } from 'node:http';
import { createApi } from './api.mjs';

export function startBffServer({ port = 4002, restBase } = {}) {
  const apiClient = createApi(restBase);
  const server = createServer(async (req, res) => {
    const url = new URL(req.url, `http://localhost:${port}`);
    if (url.pathname !== '/feed') {
      res.statusCode = 404;
      res.setHeader('content-type', 'application/json');
      res.end(JSON.stringify({ error: 'not found' }));
      return;
    }

    try {
      const limit = Number(url.searchParams.get('limit') ?? 10);
      const posts = await apiClient.get(`/posts?limit=${limit}`);
      const authorIds = [...new Set(posts.map((post) => post.authorId))];
      const users = await apiClient.get(`/users?ids=${authorIds.join(',')}`);
      const usersById = new Map(users.map((user) => [user.id, user]));
      const body = posts.map((post) => ({
        title: post.title,
        createdAt: post.createdAt,
        author: {
          name: usersById.get(post.authorId)?.name,
        },
      }));
      res.setHeader('content-type', 'application/json');
      res.end(JSON.stringify(body));
    } catch (error) {
      res.statusCode = 500;
      res.setHeader('content-type', 'application/json');
      res.end(JSON.stringify({ error: error.message }));
    }
  });
  return new Promise((resolve) => server.listen(port, () => resolve(server)));
}
