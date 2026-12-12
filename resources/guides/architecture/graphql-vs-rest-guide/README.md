# GraphQL vs REST Migration — Companion Code

Runnable companion for [GraphQL vs REST: A Measured Decision Guide](https://stackpractices.com/guides/graphql-vs-rest-guide/).

The harness renders the same feed screen five ways and counts the HTTP traffic instead of repeating the usual opinionated comparison. A screen with 10 posts and 10 distinct authors is small enough to run locally, but large enough to expose the N+1 problem.

Current checked-in run:

| Implementation | Browser → API requests | API layer → REST requests | Request bytes | Response bytes |
|---|---:|---:|---:|---:|
| REST resource endpoints orchestrated by the client | 11 | 0 | 96 | 1,207 |
| REST BFF facade over the resource API | 1 | 2 | 14 | 733 |
| GraphQL proxy with naive resolvers | 1 | 11 | 192 | 753 |
| GraphQL proxy with request-scoped DataLoader | 1 | 2 | 192 | 753 |
| Batched GraphQL repeated through a persisted-query GET | 1 | 2 | 215 | 753 |

The checked-in dataset records `screenParity.equal: true` across all five arms: each transport returned the same ten rendered post objects, so the traffic comparison stays on one screen contract.

The BFF arm is the control that keeps the comparison honest. Once server-side REST composes the screen and uses the batch endpoint, it matches the GraphQL/DataLoader downstream count: two REST calls. The protocol alone did not create the saving; server-side aggregation plus batching did.

The persisted-query result is intentionally not oversold: for this short operation the GET target with hash, variables, and extensions is **215 bytes**, larger than the normal 191-byte POST body (192 bytes once the one-byte `/` target is counted). Automatic persisted queries still matter because they can move repeat reads to GET, which CDN/API-gateway layers can cache when response headers allow it, and because real application queries are often much longer than 117 bytes of query text.

The byte breakdown is also measured: the encoded `extensions` parameter accounts for 155 of those 215 GET target bytes, while the normal POST body is 191 bytes.

The APQ probe records the real handshake: a hash-only request fails with `PERSISTED_QUERY_NOT_FOUND`, the query+hash registration returns 200, and the later hash-only GET returns 200.

## Files

| File | Purpose |
|---|---|
| `rest-server.mjs` | Fake REST API (`/posts`, `/users`, `/users?ids=`, `/posts/:id/comments`) with request counting |
| `api.mjs` | Tiny fetch client for the REST API |
| `schema.mjs` | GraphQL SDL schema (`Post`, `User`, `Comment`, `Query`) |
| `resolvers.mjs` | Naive and batched resolver factories; loaders are created per request |
| `server.mjs` | Apollo Server standalone instance with request-scoped loader context |
| `bff-server.mjs` | REST BFF facade that composes the same screen through the resource API |
| `parity.mjs` | Builds the client-orchestrated REST screen model used by the parity test |
| `measure.mjs` | Five-arm measurement harness, APQ miss/register/hit probe, and byte accounting |
| `report.mjs` | JSON/CSV artifact writer |
| `chart.mjs` | SVG renderer for the fan-out and APQ byte-anatomy charts, in English and Spanish |
| `demo.mjs` | Compact end-to-end terminal demonstration |
| `demo-format.mjs` | Formats the same measurement in wide or narrow layouts for readable captures |
| `scripts/run-measurement.mjs` | Runs the harness and writes `results/graphql-vs-rest-measurements.*` |
| `scripts/build-chart.mjs` | Rebuilds the eight localized SVG chart variants |
| `graphql-vs-rest-demo.tape` | VHS tape that captures the real desktop terminal demo |
| `graphql-vs-rest-demo-mobile.tape` | Narrow VHS tape that captures the same demo for mobile reading |
| `tests/` | Vitest coverage for fan-out, parity, reporting, APQ, and loader isolation |
| `results/` | Checked-in measurement dataset, charts, and terminal captures |

## Run

```bash
npm install
npm test          # runs the regression suite
npm run demo      # prints measured fan-out, byte anatomy, APQ, and screen parity
npm run demo:mobile # prints the same measurement in the narrow layout used by the mobile capture
npm run evidence  # regenerates the measurement JSON/CSV and SVG charts
```

Node 22.18 or newer is required. Dependency versions are exact; reinstall from `package.json` when reproducing the experiment.

To regenerate the terminal still, install VHS and ffmpeg, then run this from the companion directory:

```bash
vhs graphql-vs-rest-demo.tape
vhs graphql-vs-rest-demo-mobile.tape
```

The desktop tape executes `npm run demo` and the mobile tape executes `npm run demo:mobile`; they do not type or paste pre-recorded output.

## Measurement caveats

- Byte counts exclude headers. Browser request bytes are the request target plus request body bytes; GET requests have no body.
- Response bytes are exact JSON response body bytes from the local fixture. The REST BFF returns a bare JSON array. The 733 vs 753 byte difference is protocol shape, not performance: 19 bytes are GraphQL's standard `data` envelope and one byte is the trailing newline Apollo emits in this fixture.
- This is a local fixture, not a latency benchmark. It demonstrates request fan-out, response shape, and payload size; it does not claim production p95 latency.
- The fixture uses distinct authors intentionally. Reusing one or two authors would hide most of the batching effect through cache hits.
