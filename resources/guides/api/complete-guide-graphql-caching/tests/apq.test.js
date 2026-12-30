import { afterEach, describe, expect, it } from 'vitest';
import {
  buildPersistedGetUrl,
  persistedQueryExtension,
  registerPersistedQuery,
  executePersistedGet,
  sha256Query,
} from '../src/apq.mjs';
import { CATALOG_QUERY } from '../src/evidence.mjs';
import { createLabServer } from '../src/server.mjs';
import { buildEdgeTranscript, renderEdgeTranscript } from '../src/transcript.mjs';

let lab;

afterEach(async () => {
  if (lab) {
    await lab.server.stop();
    await lab.close?.();
    lab = undefined;
  }
});

describe('persisted query helpers', () => {
  it('hashes and serializes the APQ extension deterministically', () => {
    const hash = sha256Query('query Test { viewer { id } }');
    expect(hash).toMatch(/^[a-f0-9]{64}$/);
    expect(persistedQueryExtension('x'.repeat(64))).toEqual({
      persistedQuery: { version: 1, sha256Hash: 'x'.repeat(64) },
    });
  });

  it('round-trips Apollo Server APQ over GET after registration', async () => {
    lab = await createLabServer({ port: 4690, cacheMode: 'redis' });
    const baseUrl = `http://localhost:${lab.port}/`;
    const variables = { first: 3, locale: 'en' };
    const hash = sha256Query(CATALOG_QUERY);

    const missing = await executePersistedGet(baseUrl, hash, variables);
    expect(missing.body.errors?.[0]?.message).toBe('PersistedQueryNotFound');

    const registered = await registerPersistedQuery(baseUrl, CATALOG_QUERY, variables);
    expect(registered.body.errors).toBeUndefined();

    const hit = await executePersistedGet(baseUrl, hash, variables);
    expect(hit.body.errors).toBeUndefined();
    expect(hit.body.data.products).toHaveLength(3);
    expect(hit.headers.get('cache-control')).toContain('max-age=2');
    expect(hit.url).toContain('extensions=');
    expect(hit.url).toContain('variables=');
  });

  it('uses only extensions and variables in the persisted GET target', () => {
    const url = new URL(buildPersistedGetUrl('http://localhost:4000/', 'abc123', { first: 3, locale: 'en' }));
    expect(url.searchParams.get('query')).toBeNull();
    expect(JSON.parse(url.searchParams.get('extensions'))).toEqual({
      persistedQuery: { version: 1, sha256Hash: 'abc123' },
    });
    expect(JSON.parse(url.searchParams.get('variables'))).toEqual({ first: 3, locale: 'en' });
  });

  it('renders a transcript from the measured cold hit, repeated hit, and credentialed POST', () => {
    const requestUrl = 'http://edge/?extensions=persisted&variables=encoded';
    const transcript = buildEdgeTranscript({
      measuredAt: '2026-12-30T00:00:00.000Z',
      arm: {
        requests: [
          { variables: { first: 5, locale: 'en' }, status: 200, url: requestUrl, cacheControl: 'max-age=2, public', vary: '', edgeCache: 'MISS', dbQueries: 2 },
          { variables: { first: 5, locale: 'en' }, status: 200, url: requestUrl, cacheControl: 'max-age=2, public', vary: '', edgeCache: 'HIT', dbQueries: 0 },
        ],
      },
      viewerPost: { status: 200, cacheControl: 'no-store', vary: 'Authorization', edgeCache: '' },
    });

    expect(transcript.coldGet.edgeCache).toBe('MISS');
    expect(transcript.repeatGet.edgeCache).toBe('HIT');
    const rendered = renderEdgeTranscript(transcript);
    expect(rendered).toContain('# persisted-query GET, first=5 locale=en, cold edge');
    expect(rendered).toContain('x-graphql-edge-cache: MISS');
    expect(rendered).toContain('x-graphql-edge-cache: HIT');
    expect(rendered).toContain('cache-control: no-store');
    expect(rendered).toContain('vary: Authorization');
    expect(rendered).toContain('x-graphql-edge-cache: absent');
  });

  it('distinguishes an absent edge-status header from a present empty one', () => {
    const base = {
      measuredAt: '2026-12-30T00:00:00.000Z',
      coldGet: { variables: { first: 5, locale: 'en' }, status: 200, url: 'http://edge/?x=1', cacheControl: 'max-age=2, public', vary: '', edgeCache: 'MISS', dbQueries: 2 },
      repeatGet: { variables: { first: 5, locale: 'en' }, status: 200, url: 'http://edge/?x=1', cacheControl: 'max-age=2, public', vary: '', edgeCache: 'HIT', dbQueries: 0 },
    };

    const absent = renderEdgeTranscript({
      ...base,
      viewerPost: { status: 200, cacheControl: 'no-store', vary: 'Authorization', edgeCache: '', edgeCacheHeaderPresent: false },
    });
    const presentEmpty = renderEdgeTranscript({
      ...base,
      viewerPost: { status: 200, cacheControl: 'no-store', vary: 'Authorization', edgeCache: '', edgeCacheHeaderPresent: true },
    });

    expect(absent).toContain('x-graphql-edge-cache: absent');
    expect(presentEmpty).toContain('x-graphql-edge-cache: present-empty');
  });
});
