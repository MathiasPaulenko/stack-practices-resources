"""Bounded, coalescing memoization for functions with hashable arguments."""

from collections.abc import Callable
from copy import deepcopy
from functools import wraps
from threading import Lock
from typing import ParamSpec, TypeVar

from cachetools import TTLCache
from cachetools.keys import hashkey

P = ParamSpec("P")
R = TypeVar("R")


def memoize_ttl(
    maxsize: int = 128,
    ttl_seconds: float = 300,
    key_builder: Callable[..., object] | None = None,
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Memoize a pure function with a bounded TTL cache.

    Values are deep-copied on write and read so one caller cannot mutate the
    object another caller later receives. Use key_builder when arguments are
    not hashable or when their natural equality is not the cache key you want.
    """

    def decorator(func: Callable[P, R]) -> Callable[P, R]:
        cache = TTLCache(maxsize=maxsize, ttl=ttl_seconds)
        cache_guard = Lock()
        locks: dict[object, Lock] = {}
        locks_guard = Lock()

        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            key = key_builder(*args, **kwargs) if key_builder else hashkey(*args, **kwargs)
            with cache_guard:
                try:
                    return deepcopy(cache[key])
                except KeyError:
                    pass

            with locks_guard:
                lock = locks.setdefault(key, Lock())

            with lock:
                with cache_guard:
                    try:
                        return deepcopy(cache[key])
                    except KeyError:
                        pass
                try:
                    value = func(*args, **kwargs)
                    stored = deepcopy(value)
                    with cache_guard:
                        cache[key] = stored
                    return deepcopy(stored)
                finally:
                    with locks_guard:
                        if locks.get(key) is lock:
                            del locks[key]

        return wrapper

    return decorator


@memoize_ttl(maxsize=128, ttl_seconds=300)
def price_quote(sku: str, region: str) -> dict[str, object]:
    return {"sku": sku, "region": region, "price_cents": 1999}


if __name__ == "__main__":
    first = price_quote("sku-42", region="eu")
    first["price_cents"] = 0
    second = price_quote("sku-42", region="eu")
    assert second["price_cents"] == 1999
    print("memoized value isolated:", second)
