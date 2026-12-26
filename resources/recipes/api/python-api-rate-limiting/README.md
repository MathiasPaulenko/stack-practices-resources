# Python API Rate Limiting with Token Bucket — companion lab

Runnable companion for the StackPractices recipe. One Redis-backed token bucket
core, wired into Flask and FastAPI, plus the harness that produces every number
and transcript shown on the page.

## Layout

- `token_bucket_redis.py` — the artifact: atomic Lua token bucket (Redis `TIME`
  clock, cost, remaining, retry-after), sync and async variants, fail-open /
  fail-closed policy.
- `examples/flask_example.py` — Flask wiring (decorator, ProxyFix, API key hashing).
- `examples/fastapi_example.py` — FastAPI wiring (dependency, uvicorn proxy notes).
- `memory_bucket.py` — in-memory dev variant; used to demonstrate the multiworker
  multiplication, not recommended for production.
- `naive_bucket.py` — the broken read-modify-write limiter, only for the race experiment.
- `run_evidence.py` — evidence harness: burst/headers transcript, race matrix,
  multiworker comparison, Redis outage drill, XFF spoofing under three uvicorn
  proxy configurations, retry-after countdown probes, race interleaving timeline.
- `render_svgs.py` — renders the refill-countdown and race-timeline SVG figures
  (desktop + mobile) from the measured JSON in `evidence/`.
- `test_rate_limiting.py` — pytest suite (integration tests skip when Redis is down).
- `evidence/` — outputs of the last harness run, with `manifest.json` (versions, date).

## Run it

```bash
pip install -r requirements.txt
docker compose up -d redis
python -m pytest test_rate_limiting.py -q
python run_evidence.py
python render_svgs.py   # optional: rebuild the SVG figures
```

`run_evidence.py` pauses and unpauses the Redis container for the outage drill;
run it in the lab compose project, not against a Redis you care about.

## Methodology

Measured 2026-12-26 on Windows 11, Python 3.15.2, Redis server 8.2.13
(Docker `redis:8.2-alpine`), redis-py 8.2.0, Flask 3.1.3, FastAPI 0.135.4 — see
`evidence/manifest.json`. The race experiment is single-process asyncio, where
every read lands before any write; production overcommit varies with timing,
but anything above the nominal limit is a broken limiter. Re-running the
harness reproduces the artifacts; numbers that depend on timing may shift.
