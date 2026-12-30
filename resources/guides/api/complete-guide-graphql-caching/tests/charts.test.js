import { describe, expect, it } from 'vitest';
import {
  renderCacheKeyContractSvg,
  renderCacheMatrixSvg,
  renderInvalidationTimelineSvg,
} from '../src/charts.mjs';

const matrix = {
  measuredAt: '2026-12-30T12:00:00.000Z',
  arms: [
    { id: 'no-cache', dbQueries: 62, originFreeResponses: 0, cacheKeyVariants: 4, latencyMs: { p50: 10, p95: 18 } },
    { id: 'dataloader', dbQueries: 24, originFreeResponses: 0, cacheKeyVariants: 4, latencyMs: { p50: 8, p95: 15 } },
    { id: 'redis', dbQueries: 5, originFreeResponses: 8, cacheKeyVariants: 4, latencyMs: { p50: 6, p95: 12 } },
    { id: 'edge-apq', dbQueries: 1, originFreeResponses: 11, cacheKeyVariants: 4, latencyMs: { p50: 4, p95: 8 } },
  ],
};

const invalidation = {
  measuredAt: '2026-12-30T12:00:00.000Z',
  strategies: [
    {
      id: 'ttl',
      samples: [
        { elapsedMs: 0, server: { fresh: false }, edge: { fresh: false } },
        { elapsedMs: 1000, server: { fresh: false }, edge: { fresh: false } },
        { elapsedMs: 2100, server: { fresh: true }, edge: { fresh: true } },
      ],
    },
    {
      id: 'event',
      samples: [
        { elapsedMs: 0, server: { fresh: true }, edge: { fresh: false } },
        { elapsedMs: 2100, server: { fresh: true }, edge: { fresh: true } },
      ],
    },
    {
      id: 'versioned',
      samples: [
        { elapsedMs: 0, server: { fresh: true }, edge: { fresh: false } },
        { elapsedMs: 2100, server: { fresh: true }, edge: { fresh: true } },
      ],
    },
  ],
};

describe('evidence charts', () => {
  it('renders the cache matrix as localized desktop and mobile SVGs', () => {
    const desktop = renderCacheMatrixSvg(matrix, 'en', false);
    const mobile = renderCacheMatrixSvg(matrix, 'es', true);
    expect(desktop).toContain('Database work avoided by cache layer');
    expect(desktop).toContain('62');
    expect(desktop).toContain('2026-12-30');
    expect(desktop).toContain('width="920"');
    expect(mobile).toContain('Trabajo de base de datos evitado por capa');
    expect(mobile).toContain('width="390"');
    expect(mobile).toContain('edge-apq');
  });

  it('renders the invalidation timeline with server and edge lanes', () => {
    const svg = renderInvalidationTimelineSvg(invalidation, 'en', false);
    expect(svg).toContain('Invalidation does not propagate by itself');
    expect(svg).toContain('TTL only');
    expect(svg).toContain('event');
    expect(svg).toContain('server');
    expect(svg).toContain('edge');
    expect(svg).toContain('2.0s');
  });

  it('renders the cache-key contract from measured dimensions', () => {
    const svg = renderCacheKeyContractSvg({
      measuredAt: '2026-12-30T12:00:00.000Z',
      included: ['operation hash', 'sorted variables', 'tenant', 'locale', 'private identity'],
      excluded: ['passwords', 'session tokens', 'free-text search input'],
    }, 'en', false);
    expect(svg).toContain('A cache key is a security boundary');
    expect(svg).toContain('sorted variables');
    expect(svg).toContain('passwords');
  });
});
