"""Write-through cache backed by Redis.

Every write goes to the database first (source of truth) and then to the
cache. If the cache write fails after the DB commit, the key is deleted so
the next read reloads fresh data instead of serving a stale value.

Run the demo without a server:  pip install fakeredis
With a real Redis:              pip install redis
"""

import json
from typing import Any, Callable

try:
    import redis
except ImportError:  # pragma: no cover
    redis = None


class WriteThroughCache:
    def __init__(self, redis_client, default_ttl: int = 3600):
        self.redis = redis_client
        self.default_ttl = default_ttl

    def write(
        self,
        key: str,
        value: Any,
        db_writer: Callable[[Any], None],
        ttl: int | None = None,
    ) -> Any:
        """Write to DB first, then cache. Invalidate on cache failure."""
        db_writer(value)
        try:
            self.redis.setex(key, ttl or self.default_ttl, json.dumps(value))
        except Exception:
            # DB committed but cache write failed: evict so the next read
            # reloads fresh data instead of serving stale.
            self.redis.delete(key)
            raise
        return value

    def read(
        self,
        key: str,
        loader: Callable[[], Any],
        ttl: int | None = None,
    ) -> Any:
        """Read-through side: populate on miss."""
        cached = self.redis.get(key)
        if cached is not None:
            return json.loads(cached)
        value = loader()
        self.redis.setex(key, ttl or self.default_ttl, json.dumps(value))
        return value

    def delete(self, key: str, db_deleter: Callable[[], None]) -> None:
        db_deleter()
        self.redis.delete(key)


def _demo() -> None:
    try:
        import fakeredis
        client = fakeredis.FakeStrictRedis()
    except ImportError:
        client = redis.Redis(host="localhost", port=6379, decode_responses=True)

    store: dict[str, Any] = {}

    def db_writer(value: dict) -> None:
        store[f"user:{value['id']}"] = value

    def db_loader(user_id: str) -> dict:
        return store[f"user:{user_id}"]

    cache = WriteThroughCache(client)

    cache.write(
        "user:1",
        {"id": "1", "name": "Ana", "email": "ana@example.com"},
        db_writer,
        ttl=1800,
    )
    print("write-through committed to DB and cache")

    user = cache.read("user:1", lambda: db_loader("1"))
    print("read hit:", user)


if __name__ == "__main__":
    _demo()
