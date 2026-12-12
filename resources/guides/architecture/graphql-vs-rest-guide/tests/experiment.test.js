import { describe, it, expect } from 'vitest';

const ARM_IDS = [
  'rest-resource-orchestration',
  'graphql-naive-proxy',
  'graphql-batched-proxy',
  'graphql-batched-persisted-repeat',
];

describe('four-arm measurement harness', () => {
  it('measures browser requests, downstream fan-out, bytes, and the real APQ handshake', async () => {
    const measureModule = await import('../measure.mjs').catch(() => null);
    expect(measureModule, 'measure.mjs should export the experiment harness').not.toBeNull();

    const result = await measureModule.measureExperiment({ restPort: 4171, graphqlPort: 4170 });
    expect(result.arms.map((arm) => arm.id)).toEqual(ARM_IDS);

    const byId = Object.fromEntries(result.arms.map((arm) => [arm.id, arm]));
    const rest = byId['rest-resource-orchestration'];
    expect(rest.browserRequests).toBe(11);
    expect(rest.downstreamRestRequests).toBe(0);
    expect(rest.postsRendered).toBe(10);

    const naive = byId['graphql-naive-proxy'];
    expect(naive.browserRequests).toBe(1);
    expect(naive.downstreamRestRequests).toBe(11);
    expect(naive.postsRendered).toBe(10);
    expect(naive.downstreamPaths[0]).toBe('/posts?limit=10');
    expect(new Set(naive.downstreamPaths.slice(1)).size).toBe(10);

    const batched = byId['graphql-batched-proxy'];
    expect(batched.browserRequests).toBe(1);
    expect(batched.downstreamRestRequests).toBe(2);
    expect(batched.postsRendered).toBe(10);
    expect(batched.downstreamPaths).toEqual(['/posts?limit=10', '/users?ids=1,2,3,4,5,6,7,8,9,10']);

    const persisted = byId['graphql-batched-persisted-repeat'];
    expect(persisted.browserRequests).toBe(1);
    expect(persisted.downstreamRestRequests).toBe(2);
    expect(persisted.postsRendered).toBe(10);
    expect(persisted.method).toBe('GET');

    for (const arm of result.arms) {
      expect(Number.isInteger(arm.browserRequestBytes)).toBe(true);
      expect(Number.isInteger(arm.responseBytes)).toBe(true);
      expect(arm.browserRequestBytes).toBeGreaterThan(0);
      expect(arm.responseBytes).toBeGreaterThan(0);
    }

    expect(result.apq.missCode).toBe('PERSISTED_QUERY_NOT_FOUND');
    expect(result.apq.registrationStatus).toBe(200);
    expect(result.apq.hitStatus).toBe(200);
    expect(result.apq.hitMethod).toBe('GET');
    expect(result.apq.hash).toMatch(/^[a-f0-9]{64}$/);
  }, 20000);
});
