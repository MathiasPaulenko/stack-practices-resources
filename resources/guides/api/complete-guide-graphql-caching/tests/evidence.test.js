import { afterEach, describe, expect, it } from 'vitest';
import { createLabServer } from '../src/server.mjs';
import {
  countCacheKeyVariants,
  createVariantSequence,
  measureDirectArm,
  measureEdgeArm,
  measureInvalidationExperiment,
  measureSecurityExperiment,
  measureStampedeExperiment,
} from '../src/evidence.mjs';
import { matrixToCsv } from '../src/report.mjs';

const running = [];
let nextPort = 4680;

async function startLab(cacheMode) {
  const lab = await createLabServer({ port: nextPort++, cacheMode });
  running.push(lab);
  return lab;
}

afterEach(async () => {
  await Promise.all(running.splice(0).map(async (lab) => {
    await lab.server.stop();
    await lab.close?.();
  }));
});

describe('evidence harness', () => {
  it('uses twelve requests across four cache-key variants', () => {
    const sequence = createVariantSequence();
    expect(sequence).toHaveLength(12);
    expect(new Set(sequence.map((item) => `${item.locale}:${item.first}`)).size).toBe(4);
    expect(sequence.filter((item) => item.locale === 'en' && item.first === 5)).toHaveLength(4);
  });

  it('counts cache-key variants from the measured sequence instead of assuming four', () => {
    expect(countCacheKeyVariants([
      { locale: 'en', first: 5 },
      { locale: 'en', first: 5 },
      { locale: 'es', first: 5 },
    ])).toBe(2);
  });

  it('measures the expected database amplification for no cache, DataLoader, and Redis', async () => {
    const none = await startLab('none');
    const dataloader = await startLab('dataloader');
    const redis = await startLab('redis');

    const noneResult = await measureDirectArm({ id: 'no-cache', baseUrl: `http://localhost:${none.port}/` });
    const loaderResult = await measureDirectArm({ id: 'dataloader', baseUrl: `http://localhost:${dataloader.port}/` });
    const redisResult = await measureDirectArm({ id: 'redis', baseUrl: `http://localhost:${redis.port}/` });

    expect(noneResult.dbQueries).toBe(62);
    expect(loaderResult.dbQueries).toBe(24);
    expect(redisResult.dbQueries).toBe(5);
    expect(redisResult.originFreeResponses).toBe(8);
    expect(loaderResult.originFreeResponses).toBe(0);
  }, 20000);

  it('measures repeated persisted-query GETs as one transport arm', async () => {
    const redis = await startLab('redis');
    const result = await measureEdgeArm({
      id: 'edge-apq',
      edgeUrl: `http://localhost:${redis.port}/`,
      originUrl: `http://localhost:${redis.port}/`,
    });

    expect(result.dbQueries).toBe(5);
    expect(result.requests).toHaveLength(12);
    expect(result.persistedQueryHash).toMatch(/^[a-f0-9]{64}$/);
    expect(result.transportCache).toEqual({ hit: 0, miss: 0, expired: 0, other: 0 });
    expect(result.requests[0].url).toContain('extensions=');
    expect(result.requests[0].cacheControl).toContain('max-age=2');
    expect(result.requests[0]).toHaveProperty('vary');
    expect(result.errors).toEqual([]);
  }, 20000);

  it('measures fresh-read transitions after a mutation for TTL, event, and versioned keys', async () => {
    const redis = await startLab('redis');
    const baseUrl = `http://localhost:${redis.port}/`;
    const result = await measureInvalidationExperiment({
      originUrl: baseUrl,
      edgeUrl: baseUrl,
      durationMs: 350,
      intervalMs: 50,
    });

    expect(result.strategies.map((strategy) => strategy.id)).toEqual(['ttl', 'event', 'versioned']);
    expect(result.strategies[0].summary.server.freshAtMs).toBeNull();
    expect(result.strategies[1].summary.server.freshAtMs).toBeLessThanOrEqual(50);
    expect(result.strategies[2].summary.server.freshAtMs).toBeLessThanOrEqual(50);
    expect(result.strategies[1].samples[0]).toHaveProperty('server.price');
    for (const strategy of result.strategies) {
      expect(strategy.samples).toHaveLength(8);
      const gaps = strategy.samples.slice(1).map((sample, index) => sample.elapsedMs - strategy.samples[index].elapsedMs);
      expect(Math.min(...gaps)).toBeGreaterThanOrEqual(40);
    }
    expect(result.errors).toEqual([]);
  }, 20000);

  it('proves the vulnerable key leaks across users and the corrected key isolates them', async () => {
    const lab = await startLab('redis');
    const result = await measureSecurityExperiment({ baseUrl: `http://localhost:${lab.port}/` });

    expect(result.vulnerable.secondUserSaw).toBe('Alice');
    expect(result.vulnerable.crossUserLeak).toBe(true);
    expect(result.correct.secondUserSaw).toBe('Bob');
    expect(result.correct.correctedIsolation).toBe(true);
    expect(result.correctedKeyShape).toMatch(/^op:v1:[a-f0-9]{64}$/);
  });

  it('measures concurrent repeated GETs as one stampede experiment', async () => {
    const redis = await startLab('redis');
    const baseUrl = `http://localhost:${redis.port}/`;
    const result = await measureStampedeExperiment({
      originUrl: baseUrl,
      edgeUrl: baseUrl,
      concurrency: 6,
    });

    expect(result.arms).toHaveLength(2);
    expect(result.arms.map((arm) => arm.id)).toEqual(['lock-on', 'lock-off']);
    for (const arm of result.arms) {
      expect(arm.requests).toHaveLength(6);
      expect(arm.dbQueriesDelta).toBeGreaterThanOrEqual(2);
      expect(arm.errors).toEqual([]);
    }
    expect(result.concurrency).toBe(6);
    expect(result.errors).toEqual([]);
  }, 20000);

  it('serializes matrix rows without inventing latency units', () => {
    const csv = matrixToCsv({ arms: [
      { id: 'redis', dbQueries: 8, originFreeResponses: 8, cacheKeyVariants: 4, latencyMs: { p50: 10, p95: 20 } },
    ] });
    expect(csv).toContain('arm,db_queries,origin_free_responses,cache_key_variants,p50_ms,p95_ms');
    expect(csv).toContain('redis,8,8,4,10,20');
  });
});
