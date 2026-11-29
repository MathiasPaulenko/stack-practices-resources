/**
 * Write-through cache for redis v4+.
 *
 * DB write first (source of truth), then the cache write. If the cache
 * write fails after the DB commit, the key is deleted so the next read
 * reloads fresh data instead of serving a stale value.
 *
 * Run: npm install redis && npx ts-node write-through-cache.ts
 */

import { createClient } from 'redis';

type RedisClient = ReturnType<typeof createClient>;

export class WriteThroughCache {
  constructor(private readonly client: RedisClient, private readonly defaultTtl = 3600) {}

  async write<T>(
    key: string,
    value: T,
    dbWriter: (value: T) => Promise<void>,
    ttl?: number,
  ): Promise<T> {
    await dbWriter(value);
    try {
      await this.client.set(key, JSON.stringify(value), { EX: ttl ?? this.defaultTtl });
    } catch (error) {
      // DB committed but cache write failed: evict so the next read
      // reloads fresh data instead of serving stale.
      await this.client.del(key).catch(() => {});
      throw error;
    }
    return value;
  }

  async read<T>(key: string, loader: () => Promise<T>, ttl?: number): Promise<T> {
    const cached = await this.client.get(key);
    if (cached !== null) return JSON.parse(cached) as T;
    const value = await loader();
    await this.client.set(key, JSON.stringify(value), { EX: ttl ?? this.defaultTtl });
    return value;
  }

  async delete(key: string, dbDeleter: () => Promise<void>): Promise<void> {
    await dbDeleter();
    await this.client.del(key);
  }
}

async function demo(): Promise<void> {
  const client = createClient({ url: 'redis://localhost:6379' });
  await client.connect();

  const store = new Map<string, unknown>();
  const cache = new WriteThroughCache(client);

  await cache.write(
    'user:1',
    { id: '1', name: 'Ana', email: 'ana@example.com' },
    async (u) => {
      store.set(`user:${u.id}`, u);
    },
    1800,
  );
  console.log('write-through committed to DB and cache');

  const user = await cache.read('user:1', async () => store.get('user:1'));
  console.log('read hit:', user);

  await client.disconnect();
}

demo().catch((err) => {
  console.error(err);
  process.exit(1);
});
