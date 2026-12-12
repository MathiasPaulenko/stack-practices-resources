const DEFAULT_BASE = process.env.REST_BASE ?? 'http://localhost:4001';

export const createApi = (base = DEFAULT_BASE) => ({
  get: (path) => fetch(`${base}${path}`).then((r) => r.json()),
});

export const api = createApi();
