# GraphQL Caching — Runnable Companion Lab

Companion code for the StackPractices guide [Complete Guide to GraphQL Caching](https://stackpractices.com/guides/complete-guide-graphql-caching/).

This repository is a reproducible lab, not a collection of copy-paste snippets. It measures how GraphQL cache keys and cache placement change database work, response freshness, and cross-user isolation.

## What the lab demonstrates

- DataLoader reduces N+1 work inside one request, but it does not share results across requests.
- A Redis operation-result cache shares results across requests only when the key contains every dimension that can change the answer. Depending on the data, those dimensions can include the operation, normalized variables, tenant, locale, identity scope, and data version.
- Persisted queries over HTTP GET let nginx cache GraphQL responses at the edge.
- Invalidating the server cache does not purge an independent HTTP cache. The edge keeps serving the old response until its own TTL expires.
- A key that omits tenant or user scope can serve one user's response to another user.

The measured baseline from 2026-12-30 is deterministic for work amplification: 62 database operations without cache, 24 with DataLoader, and 5 with DataLoader plus Redis for the same 12 catalog reads. The edge arm produced 8 nginx cache hits. Latencies are included in the artifacts, but they are local container timings rather than production benchmarks.

## Requirements

- Docker Desktop with Docker Compose
- Node.js 22.18.0 or newer for local tests
- No external database or cloud service

All container images are pinned by digest in `docker-compose.yml` and `Dockerfile`.

## Quick start

```bash
npm ci
npm test
npm run evidence
```

`npm run evidence` builds the lab, starts three GraphQL variants, Redis, and the nginx edge cache, executes the measurement harness, renders the charts, and verifies the oracles. It tears the Compose project down when finished.

Useful individual commands:

```bash
npm run measure       # requires the Compose services to be running
npm run build:charts  # renders SVG charts from results/*.json
npm run verify        # checks the measurement oracles
```

## Services

| Service | Port | Purpose |
| --- | ---: | --- |
| `app-none` | 4100 | GraphQL without server-side caching |
| `app-dataloader` | 4101 | GraphQL with per-request DataLoader |
| `app-redis` | 4102 | GraphQL with DataLoader plus Redis |
| `edge` | 8080, 8081 | nginx HTTP cache in front of the Redis variant; 8081 is the identical server block without `proxy_cache_lock` |
| `redis` | internal | Shared cache and invalidation state |

## Deterministic dataset and workload

The seed dataset contains six products, six categories, and two users in different tenants. `src/data.mjs` is the entire dataset; there is no hidden fixture. The catalog workload performs 12 reads across four combinations of `first` and `locale`. Repeated combinations make cache behavior visible, while the distinct combinations show why normalized variables belong in the key.

The security workload queries `viewer` as two users. The vulnerable mode scopes the key only by operation. The corrected mode includes tenant and private identity scope.

The invalidation workload changes product `1` from price 79 to 101, then samples the server cache and edge cache every 100 ms for 5.2 seconds. Fresh means the first product price is 101.

The stampede workload fires twelve identical persisted-query GETs concurrently at the cold key for `first=6`, `locale=es`, once through the edge server with `proxy_cache_lock on` and once through an identical nginx server block with the lock removed and its own cache zone. One piece of instrumentation is deliberate and must be read as part of the methodology: the catalog product-list query carries a deliberate 50 ms delay during this experiment (`catalogDelayMs`). A cold read otherwise resolves in about two milliseconds, and twelve loopback requests can barely overlap, so the stampede window would be invisible no matter how the proxy is configured. The delay applies only to cache misses, never to hits, and the harness resets it with the rest of the lab state.

## Generated artifacts

All outputs are written under `results/`:

| Artifact | Contents |
| --- | --- |
| `cache-matrix.json` / `.csv` | Database operations, cache-key variants, origin-free responses, latency, and edge hit counts for each arm |
| `invalidation-timeline.json` / `.csv` | Fresh/stale samples for server and edge caches after a mutation |
| `security-isolation.json` | Vulnerable and corrected cache-key isolation results |
| `redis-keyspace.json` | Redis `SCAN` snapshot showing operation-result and category-entity key cardinality |
| `stampede-collapse.json` | Concurrent cold-key GET statuses, edge hit/miss counts, and origin database operations for the lock-on and lock-off arms |
| `edge-http-transcript.json` / `.txt` | Real edge HTTP observations for a cold persisted-query GET, its repeat, and a credentialed viewer POST |
| `request-log.csv` | Sanitized HTTP cache status observations; no cookies, tokens, or user payloads |
| `manifest.json` | Measurement timestamp, host properties, runtime, dependency versions, image names, and reproduction commands |
| `oracle-results.json` | Pass/fail results for the verification oracles |
| `graphql-*.svg` | Bilingual desktop and mobile charts generated from the measured data |

## Verification contract

`npm run verify` fails unless all of these hold:

1. The measured query counts are 62, 24, and 5 for no cache, DataLoader, and Redis.
2. The edge arm records at least eight HTTP cache hits.
3. The edge transcript shows the first public persisted-query GET missing with two origin database operations and its repeat hitting with zero, while the credentialed viewer POST carries `no-store` and `Vary: Authorization`.
4. Event-driven and versioned invalidation make the server cache fresh almost immediately, while the edge remains stale until its own expiration window.
5. The Redis keyspace contains four operation-result keys and five category-entity keys after the edge workload.
6. Twelve concurrent cold-edge GETs collapse to one edge miss, eleven edge hits, and two origin database operations.
7. The vulnerable viewer key is shared across users and the corrected key is not.

The old untested snippet files were retired. The executable implementation now lives in `src/`, with regression tests in `tests/`.
