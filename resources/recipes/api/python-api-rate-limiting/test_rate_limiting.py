"""Test suite for the rate limiting companion.

Integration tests need the lab Redis: docker compose up -d redis
They are skipped automatically when no server answers on localhost:6379.
"""

import asyncio
import socket
import time

import pytest

from memory_bucket import MemoryTokenBucket
from token_bucket_redis import AsyncRedisTokenBucket, RedisTokenBucket


def redis_up():
    try:
        socket.create_connection(("localhost", 6379), timeout=0.5).close()
        return True
    except OSError:
        return False


needs_redis = pytest.mark.skipif(not redis_up(), reason="lab Redis is not running")


@pytest.fixture()
def sync_bucket():
    import redis

    client = redis.Redis.from_url("redis://localhost:6379/0", decode_responses=True)
    client.flushdb()
    return RedisTokenBucket(client, capacity=5, refill_rate=1.0, scope="test")


@needs_redis
def test_burst_then_throttle(sync_bucket):
    results = [sync_bucket.check("client-a").allowed for _ in range(7)]
    assert results == [True] * 5 + [False] * 2


@needs_redis
def test_retry_after_matches_refill_math(sync_bucket):
    for _ in range(5):
        sync_bucket.check("client-a")
    decision = sync_bucket.check("client-a")
    assert not decision.allowed
    # capacity 5 at 1 token/s: the sixth request waits about one second.
    assert decision.retry_after in (1, 2)
    time.sleep(decision.retry_after + 0.1)
    assert sync_bucket.check("client-a").allowed


@needs_redis
def test_cost_consumes_multiple_tokens(sync_bucket):
    assert sync_bucket.check("client-a", cost=4).allowed
    assert sync_bucket.check("client-a", cost=2).allowed is False
    assert sync_bucket.check("client-a", cost=1).allowed


@needs_redis
def test_identities_are_isolated(sync_bucket):
    for _ in range(5):
        sync_bucket.check("client-a")
    assert sync_bucket.check("client-b").allowed


@needs_redis
def test_scopes_are_isolated(sync_bucket):
    import redis

    client = redis.Redis.from_url("redis://localhost:6379/0", decode_responses=True)
    other = RedisTokenBucket(client, capacity=5, refill_rate=1.0, scope="other")
    for _ in range(5):
        sync_bucket.check("client-a")
    assert other.check("client-a").allowed


@needs_redis
def test_headers_follow_draft12_shape(sync_bucket):
    decision = sync_bucket.check("client-a")
    assert decision.policy_header == '"default";q=5;w=5'
    assert decision.state_header.startswith('"default";a=')
    for _ in range(5):
        sync_bucket.check("client-a")
    denied = sync_bucket.check("client-a")
    assert denied.state_header == f'"default";a=0;w={denied.retry_after}'


@needs_redis
def test_fail_open_allows_when_redis_dies():
    import redis

    client = redis.Redis.from_url("redis://localhost:6399/0", decode_responses=True, socket_timeout=0.2)
    bucket = RedisTokenBucket(client, capacity=5, refill_rate=1.0, on_error="allow")
    assert bucket.check("client-a").allowed


@needs_redis
def test_fail_closed_raises_when_redis_dies():
    import redis

    client = redis.Redis.from_url("redis://localhost:6399/0", decode_responses=True, socket_timeout=0.2)
    bucket = RedisTokenBucket(client, capacity=5, refill_rate=1.0, on_error="deny")
    with pytest.raises(Exception):
        bucket.check("client-a")


@needs_redis
def test_atomic_under_concurrency():
    import redis.asyncio as aioredis

    async def run():
        client = aioredis.Redis.from_url("redis://localhost:6379/0", decode_responses=True, max_connections=300)
        await client.flushdb()
        bucket = AsyncRedisTokenBucket(client, capacity=10, refill_rate=0.01, scope="race")
        results = await asyncio.gather(*(bucket.check("same-client") for _ in range(200)))
        await client.aclose()
        return sum(1 for r in results if r.allowed)

    assert asyncio.run(run()) == 10


def test_memory_bucket_locks_and_limits():
    bucket = MemoryTokenBucket(capacity=5, refill_rate=1.0)
    results = [bucket.check("client") for _ in range(7)]
    assert results == [True] * 5 + [False] * 2


def test_memory_bucket_refills():
    bucket = MemoryTokenBucket(capacity=2, refill_rate=10.0)
    assert bucket.check("client")
    assert bucket.check("client")
    assert not bucket.check("client")
    time.sleep(0.15)
    assert bucket.check("client")


def test_examples_are_runnable():
    """The snippets inlined in the page must import and build cleanly."""
    import examples.fastapi_example as fastapi_ex
    import examples.flask_example as flask_ex

    assert fastapi_ex.app is not None
    assert flask_ex.app is not None
    routes = {r.path for r in fastapi_ex.app.routes}
    assert "/search" in routes and "/expensive-report" in routes


@needs_redis
def test_keys_expire_after_full_refill():
    """The page promises no stale accumulation: keys must carry a TTL of
    twice the full-refill time (capacity 5 at 1 token/s -> 10s)."""
    import redis

    client = redis.Redis.from_url("redis://localhost:6379/0", decode_responses=True)
    client.flushdb()
    bucket = RedisTokenBucket(client, capacity=5, refill_rate=1.0, scope="ttl")
    bucket.check("client-a")
    ttl = client.ttl("rl:ttl:client-a")
    assert 9 <= ttl <= 10


@needs_redis
def test_flask_endpoint_burst_then_429_with_headers():
    """The pattern the FAQ tells readers to copy: hit the endpoint capacity
    times, assert the next one is a 429 carrying the rate limit headers."""
    import redis

    redis.Redis.from_url("redis://localhost:6379/0").flushdb()
    from examples.flask_example import app

    client = app.test_client()
    codes = [client.get("/search").status_code for _ in range(5)]
    assert codes == [200] * 5
    denied = client.get("/search")
    assert denied.status_code == 429
    assert denied.headers["Retry-After"].isdigit()
    assert denied.headers["RateLimit-Policy"].startswith('"default";q=5')
    assert denied.headers["RateLimit"].startswith('"default";a=0')
    assert denied.content_type.startswith("application/problem+json")
