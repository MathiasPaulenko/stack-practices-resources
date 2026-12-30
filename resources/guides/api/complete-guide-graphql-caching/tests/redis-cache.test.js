import { describe, expect, it } from 'vitest';
import { scanRedisKeys, summarizeRedisKeyspace } from '../src/keyspace.mjs';
import { RedisCache } from '../src/redis-cache.mjs';

describe('RedisCache', () => {
  it('flattens node-redis scanIterator batches before deleting keys', async () => {
    const deleted = [];
    const client = {
      async *scanIterator() {
        yield ['catalog:event:en:5', 'catalog:event:es:5'];
      },
      async del(keys) {
        deleted.push(keys);
        return keys.length;
      },
    };
    const state = { redisKeys: new Set(['catalog:event:en:5', 'catalog:event:es:5']) };
    const cache = new RedisCache(client, state);

    await expect(cache.deletePattern('catalog:event:*')).resolves.toBe(2);
    expect(deleted).toEqual([[ 'catalog:event:en:5', 'catalog:event:es:5' ]]);
    expect(state.redisKeys.size).toBe(0);
  });

  it('flattens scan batches when recording the measured keyspace', async () => {
    const client = {
      async *scanIterator() {
        yield ['catalog:event:en:5', 'catalog:entity:category:c1'];
        yield 'catalog:event:es:5';
      },
    };

    await expect(scanRedisKeys(client)).resolves.toEqual([
      'catalog:event:en:5',
      'catalog:entity:category:c1',
      'catalog:event:es:5',
    ]);
  });

  it('separates operation-result keys from category entity keys', () => {
    const summary = summarizeRedisKeyspace([
      'catalog:event:es:5',
      'catalog:event:en:5',
      'catalog:entity:category:c2',
      'catalog:entity:category:c1',
    ], '2026-12-30T00:00:00.000Z');

    expect(summary.counts).toEqual({ operationResult: 2, categoryEntity: 2, total: 4 });
    expect(summary.keys).toEqual([
      'catalog:entity:category:c1',
      'catalog:entity:category:c2',
      'catalog:event:en:5',
      'catalog:event:es:5',
    ]);
    expect(summary.measuredAt).toBe('2026-12-30T00:00:00.000Z');
  });
});
