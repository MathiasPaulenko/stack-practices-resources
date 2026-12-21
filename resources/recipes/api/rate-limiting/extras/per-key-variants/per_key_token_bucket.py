"""Per-key token bucket rate limiter — one bucket per API key, user, or IP.

Extends the single-bucket version from the recipe with what production
actually needs: independent buckets per caller, per-key configuration,
and a blocking consume variant for background workers (never use the
blocking variant on a request path — reject with 429 instead).

Usage:
    limiter = RateLimiter(default_rate=10, default_capacity=20)
    limiter.configure("premium-key", rate=100, capacity=200)
    if not limiter.allow(api_key):
        return error_429()
"""
import threading
import time


class TokenBucket:
    """Single token bucket with configurable rate and capacity."""

    def __init__(self, rate: float, capacity: int):
        self.rate = rate
        self.capacity = capacity
        self._tokens = float(capacity)
        self._last_refill = time.monotonic()
        self._lock = threading.Lock()

    def _refill(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_refill
        self._tokens = min(self.capacity, self._tokens + elapsed * self.rate)
        self._last_refill = now

    def try_consume(self, tokens: int = 1) -> bool:
        """Consume tokens if available. Returns False instead of blocking."""
        with self._lock:
            self._refill()
            if self._tokens >= tokens:
                self._tokens -= tokens
                return True
            return False

    def consume(self, tokens: int = 1, timeout: float = None) -> bool:
        """Consume tokens, blocking until available or the deadline passes.

        For background workers and batch jobs. On request paths, prefer
        try_consume + 429 — a blocked request holds a thread or a connection.
        """
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            with self._lock:
                self._refill()
                if self._tokens >= tokens:
                    self._tokens -= tokens
                    return True
                wait = (tokens - self._tokens) / self.rate
            if deadline is not None and time.monotonic() + wait > deadline:
                return False
            time.sleep(wait)

    @property
    def available_tokens(self) -> float:
        with self._lock:
            self._refill()
            return self._tokens


class RateLimiter:
    """Manages per-key token buckets.

    Every API key, user, or IP gets its own bucket. Keys are created lazily
    with the default rate; configure() overrides a key before or after first
    use.
    """

    def __init__(self, default_rate: float = 10, default_capacity: int = 20):
        self.default_rate = default_rate
        self.default_capacity = default_capacity
        self._buckets = {}
        self._lock = threading.Lock()

    def configure(self, key: str, rate: float, capacity: int) -> None:
        with self._lock:
            self._buckets[key] = TokenBucket(rate, capacity)

    def _bucket_for(self, key: str) -> TokenBucket:
        with self._lock:
            if key not in self._buckets:
                self._buckets[key] = TokenBucket(self.default_rate, self.default_capacity)
            return self._buckets[key]

    def allow(self, key: str, tokens: int = 1) -> bool:
        return self._bucket_for(key).try_consume(tokens)

    def get_info(self, key: str) -> dict:
        with self._lock:
            bucket = self._buckets.get(key)
        if bucket is None:
            return {}
        return {
            "available": bucket.available_tokens,
            "rate": bucket.rate,
            "capacity": bucket.capacity,
        }


if __name__ == "__main__":
    limiter = RateLimiter(default_rate=10, default_capacity=20)
    limiter.configure("premium-key", rate=100, capacity=200)
    print(limiter.allow("anonymous"))    # True
    print(limiter.allow("premium-key"))  # True
