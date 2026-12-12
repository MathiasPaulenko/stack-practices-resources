export async function fetchRestScreen(restBase, limit = 10) {
  const get = (path) => fetch(`${restBase}${path}`).then((response) => response.json());
  const posts = await get(`/posts?limit=${limit}`);
  const authors = new Map();

  await Promise.all(posts.map(async (post) => {
    if (!authors.has(post.authorId)) {
      authors.set(post.authorId, await get(`/users/${post.authorId}`));
    }
  }));

  return posts.map((post) => ({
    title: post.title,
    createdAt: post.createdAt,
    author: {
      name: authors.get(post.authorId)?.name,
    },
  }));
}
