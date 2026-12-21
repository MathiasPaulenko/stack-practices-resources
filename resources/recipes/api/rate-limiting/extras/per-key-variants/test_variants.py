"""Tests for the per-key token bucket, tiered, and queued rate limiters.

Run: python -m pytest test_variants.py -v
"""
import time

from per_key_token_bucket import RateLimiter, TokenBucket
from tiered_rate_limiter import TieredRateLimiter
from queued_rate_limiter import QueuedRateLimiter


class TestTokenBucket:
    def test_allows_burst_up_to_capacity_then_rejects(self):
        bucket = TokenBucket(rate=1, capacity=3)
        assert [bucket.try_consume() for _ in range(4)] == [True, True, True, False]

    def test_refills_over_time(self):
        bucket = TokenBucket(rate=100, capacity=1)
        assert bucket.try_consume() is True
        assert bucket.try_consume() is False
        time.sleep(0.05)  # 5 tokens at 100/s, capped at capacity 1
        assert bucket.try_consume() is True

    def test_multi_token_consume(self):
        bucket = TokenBucket(rate=1, capacity=5)
        assert bucket.try_consume(4) is True
        assert bucket.try_consume(2) is False
        assert bucket.try_consume(1) is True

    def test_blocking_consume_waits_for_refill(self):
        bucket = TokenBucket(rate=20, capacity=1)
        assert bucket.try_consume() is True
        start = time.monotonic()
        assert bucket.consume(1, timeout=0.5) is True
        assert time.monotonic() - start >= 0.03  # one token at 20/s ≈ 50ms

    def test_blocking_consume_respects_timeout(self):
        bucket = TokenBucket(rate=1, capacity=1)
        assert bucket.try_consume() is True
        assert bucket.consume(1, timeout=0.05) is False


class TestPerKeyRateLimiter:
    def test_keys_are_independent(self):
        limiter = RateLimiter(default_rate=1, default_capacity=2)
        assert limiter.allow("a") and limiter.allow("a")
        assert limiter.allow("a") is False  # a is exhausted
        assert limiter.allow("b") is True   # b is untouched

    def test_configure_overrides_defaults(self):
        limiter = RateLimiter(default_rate=1, default_capacity=1)
        limiter.configure("premium", rate=100, capacity=100)
        assert all(limiter.allow("premium") for _ in range(50))

    def test_get_info_reflects_consumption(self):
        limiter = RateLimiter(default_rate=10, default_capacity=20)
        limiter.allow("key")
        info = limiter.get_info("key")
        assert info["capacity"] == 20
        assert info["available"] < 20
        assert limiter.get_info("unknown") == {}


class TestTieredRateLimiter:
    def test_free_tier_is_tighter_than_pro(self):
        limiter = TieredRateLimiter()
        free_results = [limiter.allow("free-key", tier="free") for _ in range(25)]
        pro_results = [limiter.allow("pro-key", tier="pro") for _ in range(25)]
        assert free_results.count(False) > 0   # free caps at 20
        assert all(pro_results)                # pro absorbs 25 easily

    def test_tier_change_reconfigures_bucket(self):
        limiter = TieredRateLimiter()
        for _ in range(20):
            limiter.allow("key", tier="free")
        assert limiter.allow("key", tier="free") is False
        assert limiter.allow("key", tier="pro") is True  # upgrade applies at once


class TestQueuedRateLimiter:
    def test_processes_everything_in_order(self):
        processed = []
        limiter = QueuedRateLimiter(rate=200, capacity=5)
        for i in range(10):
            assert limiter.submit(i, callback=processed.append) is True
        limiter.stop()
        assert processed == list(range(10))

    def test_full_queue_signals_backpressure(self):
        def slow_callback(_):
            time.sleep(0.05)

        limiter = QueuedRateLimiter(rate=100, capacity=1, max_queue=2)
        results = [limiter.submit(i, callback=slow_callback) for i in range(5)]
        assert False in results
        limiter.stop()
