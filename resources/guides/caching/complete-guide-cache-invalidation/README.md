# Complete Guide to Cache Invalidation — Companion Code

Runnable Redis invalidation patterns for the guide
[Complete Guide to Cache Invalidation](https://stackpractices.com/guides/complete-guide-cache-invalidation/)
on StackPractices.

`extras/typescript-cache-manager/cache-manager.ts` adds a TypeScript version of the same toolbox: tag-based, versioned and write-through invalidation, plus pub/sub fan-out. Prefix cleanup uses `SCAN` instead of `KEYS`.

## Files

| File | What it implements |
| --- | --- |
| `ttl_cache.py` | TTL with jitter + per-type TTL config |
| `event_driven.py` | Write-then-delete + pub/sub broadcast to L1s |
| `versioned_keys.py` | Versioned keys with byte-safe `.decode()` |
| `tag_based.py` | Tag indexing + purge-by-tag |
| `multi_tier.py` | L2 + L1 propagation via pub/sub |
| `race_safe.py` | Locked reads + double-checked locking, delayed double-delete |
| `test_invalidation.py` | pytest tests (fakeredis), including the `vb'2'` regression |
| `extras/typescript-cache-manager/cache-manager.ts` | TypeScript tag/version/write-through manager + pub/sub invalidator |

## Quick start

```bash
pip install -r requirements.txt
pytest test_invalidation.py -v
```

`r` is a Redis client (`fakeredis` in tests), `db_users` your data layer. The TypeScript file is a reference implementation: install `redis` v4+ and wire `db` to your own data layer.
