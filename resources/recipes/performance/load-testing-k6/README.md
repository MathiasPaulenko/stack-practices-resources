# Production-shaped API load testing with k6 — Companion Resources

Runnable laboratory for the [k6 API Load Tests with Verified Traffic Mix](https://stackpractices.com/recipes/load-testing-k6/) recipe.

This is a closed-loop lab, not a folder of syntax examples. Docker Compose starts a deterministic practice API, k6 applies a weighted endpoint mix with authenticated writes, and `scripts/verify_lab.py` checks the rates, write effects, drop behavior, threshold exit code, and evidence files.

## Contents

| Path | What it does |
|------|--------------|
| `api/server.js` + `api/Dockerfile` | Deterministic practice API with reads, authenticated writes, idempotency keys, seeded latency, state inspection, reset, and a checkout degradation control |
| `docker-compose.yml` | Local API plus the digest-pinned `grafana/k6:2.4.0` runner |
| `traffic-mix.json` | Designed traffic mix: rates, shares, route-level p95 budgets, and VU limits |
| `suite.js` | Production-shaped suite generated from `traffic-mix.json` with constant-arrival-rate scenarios |
| `lib/auth.js`, `lib/endpoints.js`, `lib/metrics.js` | Login, endpoint contracts, write headers, and custom verification metrics |
| `users.csv` | Pool of 12 practice users loaded through `SharedArray` |
| `smoke.js` | One-iteration gate that proves the target, auth, contracts, and write paths before a load run |
| `generator-probe.js` | Reproduces generator saturation when `maxVUs` is too small |
| `threshold-probe.js` | Reproduces a route-level p95 threshold breach and exit code 99 |
| `load-test-ci.yml` | Copy-ready GitHub Actions gate for a repository using this layout |
| `scripts/verify_lab.py` | Rebuilds the lab, runs every experiment, validates oracles, regenerates `evidence/`, and renders the figures |
| `scripts/render_evidence.py` | Renders bilingual desktop/mobile SVG evidence figures from `start-spacing.csv` and `write-distribution.csv` |
| `evidence/` | Measured reference output from the last verified run |
| `figures/` | SVG evidence figures generated from the checked-in datasets |

## Run it

You need Docker with Compose and Python 3. You do not need a local k6 installation; the k6 container is part of the lab.

```bash
cd resources/recipes/performance/load-testing-k6
python scripts/verify_lab.py
```

The verifier builds the API, runs the smoke gate and the full suite, analyzes the k6 JSON output, executes the generator and threshold probes, validates the write state, rewrites `evidence/`, regenerates `figures/`, and stops the Compose project. It prints `load-testing-k6 lab verified` only when every oracle passes.

To run the main suite manually:

```bash
docker compose up -d --build --wait api
docker compose run --rm -e BASE_URL=http://api:4010 k6 run smoke.js
docker compose run --rm -e BASE_URL=http://api:4010 \
  k6 run --summary-export /work/evidence/suite-summary.json \
  --out json=/work/.lab/suite-points.jsonl suite.js
docker compose down --remove-orphans
```

## What the verifier proves

- The measured inter-arrival rate of each endpoint stays within 1% of the designed rate.
- The suite exits 0 with all checks passing, zero failed HTTP requests, and zero dropped iterations.
- Replaying the same idempotency key returns the same write without creating a second server-side record.
- Reusing that key with a different user's token is rejected with 409 and creates no write.
- The checked-in reference run leaves matching write-attempt and created-write counts in `evidence/write-safety-proof.json`: no replayed keys, no cross-user key conflicts, and traffic spread across 12 users. Exact totals can move on the final duration boundary.
- In the checked-in 50 iterations/s probe, the constrained generator drops planned starts while the corrected cap drops none; `evidence/generator-probe.json` records the exact totals. Totals can move by one on the duration boundary, so the oracle is drop behavior rather than a fixed total.
- Degrading checkout to about 650 ms crosses `p(95)<450` for `http_req_duration{endpoint:checkout_write}` and k6 exits 99.
- `evidence/verification-manifest.json` records the measurement date, k6 version, Docker version, image digests, artifact hashes, commands, and caveats.

## Adapt it to a real service

Point `BASE_URL` at a staging service only after replacing the practice login, users, data partitioning, idempotency rules, and reset strategy with the equivalent controls of that service. The `/__state`, `/__reset`, and `/__control/*` endpoints belong to the practice API; never copy them into a production service.

The measured API is deliberately small and deterministic. It validates the load-test engineering, not the production capacity of any real system.
