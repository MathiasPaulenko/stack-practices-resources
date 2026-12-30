function globToRegExp(pattern) {
  const escaped = pattern.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replaceAll('*', '.*');
  return new RegExp(`^${escaped}$`);
}

export function createMemoryRedis() {
  const values = new Map();
  const expirations = new Map();

  const prune = (key) => {
    const expiresAt = expirations.get(key);
    if (expiresAt && expiresAt <= Date.now()) {
      values.delete(key);
      expirations.delete(key);
    }
  };

  return {
    isOpen: true,
    async connect() {},
    async quit() {},
    async get(key) {
      prune(key);
      return values.get(key) ?? null;
    },
    async set(key, value, options = {}) {
      values.set(key, value);
      if (options.EX) {
        expirations.set(key, Date.now() + options.EX * 1000);
      } else {
        expirations.delete(key);
      }
      return 'OK';
    },
    async mGet(keys) {
      return Promise.all(keys.map((key) => this.get(key)));
    },
    async del(keys) {
      const list = Array.isArray(keys) ? keys : [keys];
      let removed = 0;
      for (const key of list) {
        if (values.delete(key)) removed += 1;
        expirations.delete(key);
      }
      return removed;
    },
    async incr(key) {
      const next = Number(values.get(key) ?? 0) + 1;
      values.set(key, String(next));
      return next;
    },
    async flushDb() {
      values.clear();
      expirations.clear();
      return 'OK';
    },
    async *scanIterator({ MATCH = '*' } = {}) {
      const matcher = globToRegExp(MATCH);
      for (const key of [...values.keys()]) {
        prune(key);
        if (values.has(key) && matcher.test(key)) {
          yield key;
        }
      }
    },
  };
}

export class RedisCache {
  constructor(client, state) {
    this.client = client;
    this.state = state;
  }

  async getJson(key) {
    const raw = await this.client.get(key);
    return raw ? JSON.parse(raw) : null;
  }

  async mGetJson(keys) {
    const values = await this.client.mGet(keys);
    return values.map((raw) => (raw ? JSON.parse(raw) : null));
  }

  async setJson(key, value, { ttlSeconds } = {}) {
    this.state.redisKeys.add(key);
    await this.client.set(key, JSON.stringify(value), ttlSeconds ? { EX: ttlSeconds } : {});
  }

  async deletePattern(pattern) {
    const keys = [];
    for await (const batch of this.client.scanIterator({ MATCH: pattern, COUNT: 100 })) {
      keys.push(...(Array.isArray(batch) ? batch : [batch]));
    }
    if (keys.length > 0) {
      await this.client.del(keys);
    }
    for (const key of keys) {
      this.state.redisKeys.delete(key);
    }
    return keys.length;
  }

  async flushLabKeys() {
    const removedCatalog = await this.deletePattern('catalog:*');
    const removedOperations = await this.deletePattern('op:*');
    this.state.redisKeys.clear();
    this.state.operationKeys.clear();
    return removedCatalog + removedOperations;
  }

  async close() {
    if (this.client.isOpen) {
      await this.client.quit();
    }
  }
}
