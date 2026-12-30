import { describe, expect, it } from 'vitest';
import { evaluateEvidence } from '../src/oracles.mjs';

function regularSamples(durationMs = 5200, intervalMs = 100) {
  const count = Math.floor(durationMs / intervalMs) + 1;
  return Array.from({ length: count }, (_, index) => ({ elapsedMs: index * intervalMs }));
}

function evidenceFixture() {
  return {
    matrix: {
      arms: [
        { id: 'no-cache', dbQueries: 62, cacheKeyVariants: 4, errors: [] },
        { id: 'dataloader', dbQueries: 24, cacheKeyVariants: 4, errors: [] },
        { id: 'redis', dbQueries: 5, cacheKeyVariants: 4, errors: [] },
        { id: 'edge-apq', dbQueries: 5, cacheKeyVariants: 4, errors: [], transportCache: { hit: 8, miss: 4, expired: 0, other: 0 } },
      ],
    },
    edgeTranscript: {
      coldGet: { status: 200, cacheControl: 'max-age=2, public', edgeCache: 'MISS', dbQueries: 2, url: 'http://edge/?same=1', errors: [] },
      repeatGet: { status: 200, cacheControl: 'max-age=2, public', edgeCache: 'HIT', dbQueries: 0, url: 'http://edge/?same=1', errors: [] },
      viewerPost: { status: 200, cacheControl: 'no-store', vary: 'Authorization', edgeCache: '', edgeCacheHeaderPresent: false },
    },
    invalidation: {
      errors: [],
      methodology: { sampleIntervalMs: 100, durationMs: 5200 },
      strategies: [
        { id: 'ttl', samples: regularSamples(), summary: { server: { freshAtMs: 2000 }, edge: { freshAtMs: 2000 } } },
        { id: 'event', samples: regularSamples(), summary: { server: { freshAtMs: 0 }, edge: { freshAtMs: 2000 } } },
        { id: 'versioned', samples: regularSamples(), summary: { server: { freshAtMs: 0 }, edge: { freshAtMs: 2000 } } },
      ],
    },
    stampede: {
      errors: [],
      arms: [
        { id: 'lock-on', dbQueriesDelta: 2, transportCache: { hit: 11, miss: 1, expired: 0, other: 0 }, errors: [] },
        { id: 'lock-off', dbQueriesDelta: 14, transportCache: { hit: 0, miss: 12, expired: 0, other: 0 }, errors: [] },
      ],
    },
    keyspace: {
      counts: { operationResult: 4, categoryEntity: 5, total: 9 },
    },
    security: {
      vulnerable: { crossUserLeak: true, keys: ['op:v1:a'] },
      correct: { correctedIsolation: true, keys: ['op:v1:a', 'op:v1:b'] },
    },
  };
}

describe('evidence oracles', () => {
  it('passes when the measured artifacts demonstrate the three core claims', () => {
    const checks = evaluateEvidence(evidenceFixture());
    expect(checks.every((check) => check.passed)).toBe(true);
    expect(checks.map((check) => check.id)).toEqual([
      'matrix-amplification',
      'matrix-edge-transport',
      'edge-http-transcript',
      'invalidation-strategies',
      'stampede-collapse',
      'keyspace-cardinality',
      'security-isolation',
    ]);
  });

  it('fails closed when a layer measurement is missing or contradicts the claim', () => {
    const broken = evidenceFixture();
    broken.matrix.arms[0].dbQueries = 24;
    broken.invalidation.strategies[1].summary.server.freshAtMs = 900;
    broken.security.correct.correctedIsolation = false;

    const checks = evaluateEvidence(broken);
    expect(checks.find((check) => check.id === 'matrix-amplification').passed).toBe(false);
    expect(checks.find((check) => check.id === 'invalidation-strategies').passed).toBe(false);
    expect(checks.find((check) => check.id === 'security-isolation').passed).toBe(false);
  });

  it('fails when the measured cardinality no longer matches the four documented variants', () => {
    const broken = evidenceFixture();
    broken.matrix.arms.forEach((candidate) => {
      candidate.cacheKeyVariants = 5;
    });

    const checks = evaluateEvidence(broken);
    expect(checks.find((check) => check.id === 'matrix-amplification').passed).toBe(false);
  });
  it('fails when the HTTP transcript no longer proves the edge boundary', () => {
    const broken = evidenceFixture();
    broken.edgeTranscript.repeatGet.edgeCache = 'MISS';
    broken.edgeTranscript.viewerPost.cacheControl = 'max-age=2, public';

    const checks = evaluateEvidence(broken);
    expect(checks.find((check) => check.id === 'edge-http-transcript').passed).toBe(false);
  });

  it('fails when the viewer edge-status header is present but empty', () => {
    const broken = evidenceFixture();
    broken.edgeTranscript.viewerPost.edgeCacheHeaderPresent = true;

    const checks = evaluateEvidence(broken);
    expect(checks.find((check) => check.id === 'edge-http-transcript').passed).toBe(false);
  });

  it('fails when the TTL edge layer stops being independent', () => {
    const broken = evidenceFixture();
    broken.invalidation.strategies[0].summary.edge.freshAtMs = 0;

    const checks = evaluateEvidence(broken);
    expect(checks.find((check) => check.id === 'invalidation-strategies').passed).toBe(false);
  });


  it('fails when invalidation samples no longer arrive at the documented cadence', () => {
    const broken = evidenceFixture();
    broken.invalidation.strategies[0].samples.push({ elapsedMs: 5101 }, { elapsedMs: 5102 });

    const checks = evaluateEvidence(broken);
    expect(checks.find((check) => check.id === 'invalidation-strategies').passed).toBe(false);
  });

  it('fails when the Redis keyspace does not show the documented cardinality split', () => {
    const broken = evidenceFixture();
    broken.keyspace.counts.operationResult = 3;

    const checks = evaluateEvidence(broken);
    expect(checks.find((check) => check.id === 'keyspace-cardinality').passed).toBe(false);
  });

  it('fails when concurrent cold GETs stop collapsing at the edge', () => {
    const broken = evidenceFixture();
    broken.stampede.arms[0].dbQueriesDelta = 12;
    broken.stampede.arms[0].transportCache.hit = 2;

    const checks = evaluateEvidence(broken);
    expect(checks.find((check) => check.id === 'stampede-collapse').passed).toBe(false);
  });

  it('fails when the lock-off control arm stops fanning out to the origin', () => {
    const broken = evidenceFixture();
    broken.stampede.arms[1].transportCache = { hit: 11, miss: 1, expired: 0, other: 0 };
    broken.stampede.arms[1].dbQueriesDelta = 2;

    const checks = evaluateEvidence(broken);
    expect(checks.find((check) => check.id === 'stampede-collapse').passed).toBe(false);
  });

});
