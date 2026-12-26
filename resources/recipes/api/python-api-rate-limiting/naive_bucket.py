"""The broken read-modify-write limiter, kept only for the race experiment.

Every step is a separate round trip: read the balance, compute in Python,
write it back. Two concurrent callers can read the same balance, both pass
the check and both write — the classic check-then-act race. Do not copy this
into anything; it exists so evidence/race.json can measure how much it
overcommits compared with the atomic Lua version.
"""

import time


async def naive_check(redis_client, key, capacity, cost=1):
    data = await redis_client.hgetall(key)
    tokens = float(data.get("tokens", capacity))
    if tokens >= cost:
        tokens -= cost
        await redis_client.hset(key, mapping={"tokens": tokens, "ts": time.time()})
        return True
    return False
