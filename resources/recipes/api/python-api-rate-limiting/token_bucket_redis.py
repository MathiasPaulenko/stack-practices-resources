"""Redis-backed token bucket rate limiter.

One Lua script does refill-check-deduct atomically on the Redis server, so
every worker and instance shares the same bucket without races. The clock
comes from Redis TIME, not the application server: drifting app clocks cannot
corrupt the refill math.
"""

import math
from dataclasses import dataclass

TOKEN_BUCKET_LUA = """
local key      = KEYS[1]
local capacity = tonumber(ARGV[1])
local rate     = tonumber(ARGV[2])
local cost     = tonumber(ARGV[3])

local t   = redis.call('TIME')
local now = tonumber(t[1]) + tonumber(t[2]) / 1000000

local data   = redis.call('HMGET', key, 'tokens', 'ts')
local tokens = tonumber(data[1]) or capacity
local ts     = tonumber(data[2]) or now

local elapsed = math.max(0, now - ts)
tokens = math.min(capacity, tokens + elapsed * rate)

local allowed = 0
local wait    = 0
if tokens >= cost then
  tokens  = tokens - cost
  allowed = 1
else
  wait = (cost - tokens) / rate
end

redis.call('HSET', key, 'tokens', tokens, 'ts', now)
-- The key only needs to live until the bucket is full again; idle clients
-- would otherwise accumulate keys forever.
redis.call('EXPIRE', key, math.ceil((capacity / rate) * 2))

return {allowed, math.floor(tokens), math.ceil(wait)}
"""


@dataclass
class Decision:
    allowed: bool
    remaining: int       # whole tokens left after this request
    retry_after: int     # seconds until `cost` tokens are available (0 if allowed)
    capacity: int
    window: int          # seconds for a full refill: the policy window

    @property
    def policy_header(self) -> str:
        return f'"default";q={self.capacity};w={self.window}'

    @property
    def state_header(self) -> str:
        # draft-ietf-httpapi-ratelimit-headers-12: a=available quota, w=effective
        # window. On success w is the policy window; when throttled w matches
        # Retry-After so Retry-After never precedes the end of the window.
        w = self.window if self.allowed else self.retry_after
        return f'"default";a={self.remaining};w={w}'


class RedisTokenBucket:
    """Sync token bucket backed by Redis (Flask and other WSGI apps)."""

    def __init__(self, redis_client, capacity, refill_rate, scope="default", on_error="deny"):
        if refill_rate <= 0:
            raise ValueError("refill_rate must be positive")
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.scope = scope
        self.on_error = on_error  # "allow" fails open, "deny" fails closed
        self.window = math.ceil(capacity / refill_rate)
        self._script = redis_client.register_script(TOKEN_BUCKET_LUA)

    def check(self, identity, cost=1) -> Decision:
        key = f"rl:{self.scope}:{identity}"
        try:
            allowed, remaining, wait = self._script(
                keys=[key], args=[self.capacity, self.refill_rate, cost]
            )
        except Exception:
            if self.on_error == "allow":
                return Decision(True, self.capacity, 0, self.capacity, self.window)
            raise
        return Decision(bool(allowed), int(remaining), int(wait), self.capacity, self.window)


class AsyncRedisTokenBucket:
    """Async token bucket backed by redis.asyncio (FastAPI/Starlette)."""

    def __init__(self, redis_client, capacity, refill_rate, scope="default", on_error="deny"):
        if refill_rate <= 0:
            raise ValueError("refill_rate must be positive")
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        self.capacity = capacity
        self.refill_rate = refill_rate
        self.scope = scope
        self.on_error = on_error
        self.window = math.ceil(capacity / refill_rate)
        self._script = redis_client.register_script(TOKEN_BUCKET_LUA)

    async def check(self, identity, cost=1) -> Decision:
        key = f"rl:{self.scope}:{identity}"
        try:
            allowed, remaining, wait = await self._script(
                keys=[key], args=[self.capacity, self.refill_rate, cost]
            )
        except Exception:
            if self.on_error == "allow":
                return Decision(True, self.capacity, 0, self.capacity, self.window)
            raise
        return Decision(bool(allowed), int(remaining), int(wait), self.capacity, self.window)
