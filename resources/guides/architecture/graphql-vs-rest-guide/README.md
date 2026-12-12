# GraphQL vs REST Migration — Companion Code

Runnable companion for [GraphQL vs REST: A Measured Decision Guide](https://stackpractices.com/guides/graphql-vs-rest-guide/).

The harness renders the same feed screen four ways and counts the HTTP traffic instead of repeating the usual opinionated comparison. A screen with 10 posts and 10 distinct authors is small enough to run locally, but large enough to expose the N+1 problem.

Current checked-in run:

| Implementation | Browser → API requests | GraphQL → REST requests | Request bytes | Response bytes |
|---|---:|---:|---:|---:|
| REST resource endpoints orchestrated by the client | 11 | 0 | 96 | 1,207 |
| GraphQL proxy with naive resolvers | 1 | 11 | 192 | 753 |
| GraphQL proxy with request-scoped DataLoader | 1 | 2 | 192 | 753 |
| Batched GraphQL repeated through a persisted-query GET | 1 | 2 | 215 | 753 |

The persisted-query result is intentionally not oversold: for this short operation the GET target with hash, variables, and extensions is **215 bytes**, larger than the normal 191-byte POST body (192 bytes once the one-byte `/` target is counted). Automatic persisted queries still matter because they can move repeat reads to GET, which CDN/API-gateway layers can cache when response headers allow it, and because real application queries are often much longer than 117 bytes of query text.

The APQ probe records the real handshake: a hash-only request fails with `PERSISTED_QUERY_NOT_FOUND`, the query+hash registration returns 200, and the later hash-only GET returns 200.

## Files

| File | Purpose |
|---|---|
| `rest-server.mjs` | Fake REST API (`/posts`, `/users`, `/users?ids=`, `/posts/:id/comments`) with request counting |
| `api.mjs` | Tiny fetch client for the REST API |
| `schema.mjs` | GraphQL SDL schema (`Post`, `User`, `Comment`, `Query`) |
| `resolvers.mjs` | Naive and batched resolver factories; loaders are created per request |
| `server.mjs` | Apollo Server standalone instance with request-scoped loader context |
| `parity.mjs` | Shapes the REST and GraphQL responses into the same screen model |
| `measure.mjs` | Four-arm measurement harness and APQ miss/register/hit probe |
| `report.mjs` | JSON/CSV artifact writer |
| `chart.mjs` | SVG renderer for the fan-out chart, in English and Spanish |
| `demo.mjs` | Compact end-to-end terminal demonstration |
| `scripts/run-measurement.mjs` | Runs the harness and writes `results/graphql-vs-rest-measurements.*` |
| `scripts/build-chart.mjs` | Rebuilds the four localized SVG chart variants |
| `graphql-vs-rest-demo.tape` | VHS tape that captures the real desktop terminal demo |
| `graphql-vs-rest-demo-mobile.tape` | Narrow VHS tape that captures the same demo for mobile reading |
| `tests/` | Vitest coverage for fan-out, parity, reporting, APQ, and loader isolation |
| `results/` | Checked-in measurement dataset, charts, and terminal captures |

## Run

```bash
npm install
npm test          # runs the regression suite
npm run demo      # prints the measured fan-out and APQ handshake
npm run evidence  # regenerates the measurement JSON/CSV and SVG charts
```

Node 22.18 or newer is required. Dependency versions are exact; reinstall from `package.json` when reproducing the experiment.

To regenerate the terminal still, install VHS and ffmpeg, then run this from the companion directory:

```bash
vhs graphql-vs-rest-demo.tape
vhs graphql-vs-rest-demo-mobile.tape
```

The tapes execute `npm run demo`; they do not type or paste pre-recorded output.

## Measurement caveats

- Byte counts exclude headers. Browser request bytes are the request target plus request body bytes; GET requests have no body.
- Response bytes are exact JSON response body bytes from the local fixture.
- This is a local fixture, not a latency benchmark. It demonstrates request fan-out, response shape, and payload size; it does not claim production p95 latency.
- The fixture uses distinct authors intentionally. Reusing one or two authors would hide most of the batching effect through cache hits.
