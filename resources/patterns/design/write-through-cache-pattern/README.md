# Write-Through Cache Pattern — Companion Code

Runnable versions of the write-through cache implementations from the
[Write-Through Cache Pattern](https://stackpractices.com/patterns/write-through-cache-pattern/)
resource on StackPractices.

## Files

| File | Description |
|------|-------------|
| `write_through_cache.py` | Python `WriteThroughCache` backed by Redis: DB-first write order, invalidate-on-cache-failure, and a read-through `read()` for the miss path. Includes a demo runnable with `fakeredis` |
| `write-through-cache.ts` | TypeScript `WriteThroughCache` for redis v4: same semantics — `write()` commits to DB then cache, `read()` populates on miss |

## Requirements

- Python: `pip install redis` — or `pip install fakeredis` to run the demo without a server
- TypeScript: `redis` v4+ (`npm install redis`), `ts-node`, and a Redis server

## Notes

- The write order is the pattern: DB first, cache second. Reversing it
  can leave uncommitted data in the cache when the DB write fails.
- The `delete(key)` on cache-write failure is what bounds staleness to a
  single read instead of lasting until TTL expiry.
- The TTL is a safety net for writers that bypass the cache (migrations,
  other services) — it is not the consistency mechanism.
