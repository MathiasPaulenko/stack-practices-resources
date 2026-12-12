import { describe, it, expect } from 'vitest';

function fixture() {
  return {
    arms: [
      { id: 'rest-resource-orchestration', browserRequests: 11, responseBytes: 1207 },
      { id: 'rest-bff-facade', browserRequests: 1, downstreamRestRequests: 2, responseBytes: 733 },
      { id: 'graphql-naive-proxy', browserRequests: 1, downstreamRestRequests: 11, downstreamPaths: ['/posts?limit=10', '/users/1'] },
      { id: 'graphql-batched-proxy', browserRequests: 1, downstreamRestRequests: 2, downstreamPaths: ['/posts?limit=10', '/users?ids=1,2,3,4,5,6,7,8,9,10'] },
      { id: 'graphql-batched-persisted-repeat', method: 'GET', browserRequestBytes: 215 },
    ],
    screenParity: {
      equal: true,
      postsRendered: 10,
      comparedArms: [
        'rest-resource-orchestration',
        'rest-bff-facade',
        'graphql-naive-proxy',
        'graphql-batched-proxy',
        'graphql-batched-persisted-repeat',
      ],
    },
    apq: {
      missCode: 'PERSISTED_QUERY_NOT_FOUND',
      registrationStatus: 200,
      hitStatus: 200,
      hash: '929ffd8d007222f77af5a87765a15db36f1feee5d9bc28e48b9aff8167d1563e',
      queryTextBytes: 117,
      byteAnatomy: {
        normalPost: { parts: [{ id: 'target', bytes: 1 }, { id: 'body', bytes: 191 }] },
        persistedGet: { totalBytes: 215, parts: [{ id: 'extensions', bytes: 155 }] },
      },
    },
  };
}

describe('narrow terminal demo output', () => {
  it('keeps every line narrow enough for the mobile capture without dropping the measurements', async () => {
    const formatModule = await import('../demo-format.mjs').catch(() => null);
    expect(formatModule, 'demo-format.mjs should export formatDemo').not.toBeNull();

    const output = formatModule.formatDemo(fixture(), { narrow: true });
    const lines = output.trimEnd().split('\n');

    expect(Math.max(...lines.map((line) => line.length))).toBeLessThanOrEqual(48);
    expect(output).toContain('REST BFF facade');
    expect(output).toContain('2 downstream REST requests');
    expect(output).toContain('/users?ids=1,2,3,4,5,6,7,8,9,10');
    expect(output).toContain('PERSISTED_QUERY_NOT_FOUND');
    expect(output).toContain('extensions: 155/215 GET bytes');
  });

  it('reports measured screen parity in wide and narrow output', async () => {
    const formatModule = await import('../demo-format.mjs');

    const wide = formatModule.formatDemo(fixture());
    const narrow = formatModule.formatDemo(fixture(), { narrow: true });

    expect(wide).toContain('Screen parity      : PASS — 5 arms render the same 10 posts');
    expect(narrow).toContain('Screen parity');
    expect(narrow).toContain('PASS: 5 arms, same 10 posts');
  });
});
