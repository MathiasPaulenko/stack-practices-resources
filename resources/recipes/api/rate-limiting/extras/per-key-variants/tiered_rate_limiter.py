"""Tiered rate limiting — different rates per subscription tier.

Free keys get 10 req/s with a burst of 20, pro gets 100/200, enterprise
1000/2000. The limiter tracks which tier each key was configured with and
reconfigures the bucket when the tier changes (an upgrade takes effect on
the next request instead of never).

Usage:
    limiter = TieredRateLimiter()
    if not limiter.allow(api_key, tier=user_tier(api_key)):
        return error_429()
"""
from per_key_token_bucket import RateLimiter


class TieredRateLimiter:
    TIER_CONFIG = {
        "free": {"rate": 10, "capacity": 20},
        "pro": {"rate": 100, "capacity": 200},
        "enterprise": {"rate": 1000, "capacity": 2000},
    }

    def __init__(self):
        self._limiter = RateLimiter()
        self._key_tiers = {}

    def allow(self, api_key: str, tier: str = "free") -> bool:
        config = self.TIER_CONFIG.get(tier, self.TIER_CONFIG["free"])
        if self._key_tiers.get(api_key) != tier:
            self._limiter.configure(api_key, config["rate"], config["capacity"])
            self._key_tiers[api_key] = tier
        return self._limiter.allow(api_key)


if __name__ == "__main__":
    limiter = TieredRateLimiter()
    print(limiter.allow("key-1", tier="free"))  # True
    print(limiter.allow("key-1", tier="pro"))   # True — reconfigured on upgrade
