import { describe, it, expect, beforeAll, afterAll } from 'vitest';
import { startRestServer } from '../rest-server.mjs';
import { startGraphql } from '../server.mjs';
import { SCREEN_QUERY } from '../measure.mjs';

const REST_PORT = 4281;
const GRAPHQL_PORT = 4280;

let rest;
beforeAll(async () => { rest = await startRestServer(REST_PORT); });
afterAll(() => rest.close());

describe('REST/GraphQL screen parity', () => {
  it('the batched GraphQL facade returns the same screen fields as REST orchestration', async () => {
    const parityModule = await import('../parity.mjs').catch(() => null);
    expect(parityModule, 'parity.mjs should export fetchRestScreen').not.toBeNull();

    const restBase = `http://localhost:${REST_PORT}`;
    const restScreen = await parityModule.fetchRestScreen(restBase, 10);
    const gql = await startGraphql({ batched: true, port: GRAPHQL_PORT, restBase });
    try {
      const response = await fetch(`http://localhost:${GRAPHQL_PORT}/`, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify({
          operationName: 'FeedScreen',
          query: SCREEN_QUERY,
          variables: { limit: 10 },
        }),
      }).then((r) => r.json());

      expect(response.data.posts).toEqual(restScreen);
    } finally {
      await gql.server.stop();
    }
  });
});
