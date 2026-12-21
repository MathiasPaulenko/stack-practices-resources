# FastAPI and Redis Rate Limiting — Extra

Redis-backed implementations migrated from the retired FastAPI/Redis recipe. They complement the main companion, which focuses on the in-memory bucket and Flask example.

## Contents

| File | Description |
| --- | --- |
| `sliding_window.py` | Sliding window limiter using Redis sorted sets |
| `redis_token_bucket.py` | Atomic token bucket using a Redis Lua script |
| `fixed_window.py` | Fixed window limiter using Redis `INCR` |
| `middleware.py` | FastAPI middleware, per-endpoint decorator, and runnable app |
| `test_rate_limiting.py` | Unit tests for all three limiters using fakeredis |

## Run

```bash
pip install fastapi redis uvicorn fakeredis pytest
uvicorn middleware:app --reload
pytest test_rate_limiting.py -v
```

The app expects Redis on `localhost:6379`. The tests use fakeredis and do not need a Redis server.

## Algorithm trade-offs

| Algorithm | Burst handling | Accuracy | Redis operations |
| --- | --- | --- | --- |
| Sliding window | No bursts | High | ZSET pipeline |
| Token bucket | Bursts up to capacity | Medium | Lua script |
| Fixed window | Double bursts at boundaries | Low | INCR + EXPIRE |

## Source

- [Python API Rate Limiting with Token Bucket — StackPractices](https://stackpractices.com/recipes/python-api-rate-limiting/)
- [Rate Limiting de API en Python — StackPractices](https://stackpractices.com/es/recipes/python-api-rate-limiting/)
