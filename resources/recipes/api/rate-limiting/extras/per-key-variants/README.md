# Per-Key Token Bucket and Variants

Extras for the [Rate Limiting recipe](https://stackpractices.com/recipes/rate-limiting/): the pieces beyond the single-bucket versions on the page. Everything here is in-memory and single-process — for multi-instance deployments use the Redis versions from the recipe and the [api-rate-limiting companion](../../api-rate-limiting/).

## What's included

| File | What it adds over the recipe's basic bucket |
|------|---------------------------------------------|
| `per_key_token_bucket.py` | `RateLimiter` managing one bucket per API key/user/IP, per-key `configure()`, and a blocking `consume()` for background workers |
| `tiered_rate_limiter.py` | Free/pro/enterprise rates per key, with reconfiguration when a key changes tier |
| `queued_rate_limiter.py` | Queue-and-drain variant: instead of rejecting excess work, a worker thread consumes it at the configured rate — the right shape for batch jobs and outbound webhooks, wrong for inbound request paths |
| `test_variants.py` | pytest suite: burst capacity, refill, multi-token consume, blocking with timeout, per-key independence, tier upgrades, queue draining and backpressure |

## Quick start

```bash
python per_key_token_bucket.py   # True / True
python tiered_rate_limiter.py    # True / True
python queued_rate_limiter.py    # [0, 1, 2]
python -m pytest test_variants.py -v
```

## Usage notes

- **Blocking `consume()` is for workers, not requests.** A blocked request holds a thread and a connection; on request paths use `try_consume()` and return 429.
- **A full queue is the backpressure signal.** When `submit()` returns False, the producer is outpacing the drain rate — that's the moment to scale workers or shed load, not to grow the queue.
- **In-memory means per-instance.** These buckets enforce the limit per process; N instances behind a load balancer multiply it by N. Move the counter to Redis the moment a second instance exists.
