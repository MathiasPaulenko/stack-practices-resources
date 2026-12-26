"""FastAPI wiring: dependency that applies an AsyncRedisTokenBucket per endpoint.

Run Redis first: docker compose up -d redis
Then: uvicorn examples.fastapi_example:app --forwarded-allow-ips 127.0.0.1
"""

import hashlib

import redis.asyncio as redis
from fastapi import Depends, FastAPI, HTTPException, Request, Response

from token_bucket_redis import AsyncRedisTokenBucket

pool = redis.Redis.from_url("redis://localhost:6379/0", decode_responses=True)
app = FastAPI()


def client_identity(request: Request) -> str:
    api_key = request.headers.get("X-API-Key")
    if api_key:
        # Never store raw API keys in Redis: the hash is enough to partition.
        return "key:" + hashlib.sha256(api_key.encode()).hexdigest()[:16]
    # Behind a proxy, request.client.host is the proxy unless uvicorn runs with
    # --forwarded-allow-ips restricted to your proxy addresses. Never "*".
    host = request.client.host if request.client else "unknown"
    return "ip:" + host


def rate_limit(scope: str, capacity: int, refill_rate: float, cost: int = 1):
    bucket = AsyncRedisTokenBucket(pool, capacity, refill_rate, scope=scope)

    async def dependency(request: Request, response: Response) -> None:
        decision = await bucket.check(client_identity(request), cost=cost)
        response.headers["RateLimit-Policy"] = decision.policy_header
        response.headers["RateLimit"] = decision.state_header
        if not decision.allowed:
            # HTTPException builds its own response: headers set only on the
            # injected `response` never reach the client, so pass them here too.
            raise HTTPException(
                status_code=429,
                detail={
                    "type": "https://iana.org/assignments/http-problem-types#quota-exceeded",
                    "title": "Request cannot be satisfied as assigned quota has been exceeded",
                    "status": 429,
                    "violated-policies": ["default"],
                },
                headers={
                    "Retry-After": str(decision.retry_after),
                    "RateLimit-Policy": decision.policy_header,
                    "RateLimit": decision.state_header,
                },
            )

    return dependency


@app.get("/search", dependencies=[Depends(rate_limit("search", capacity=5, refill_rate=5 / 60))])
async def search():
    return {"results": []}


@app.get("/expensive-report", dependencies=[Depends(rate_limit("report", capacity=20, refill_rate=20 / 60, cost=5))])
async def expensive_report():
    return {"report": "queued"}
