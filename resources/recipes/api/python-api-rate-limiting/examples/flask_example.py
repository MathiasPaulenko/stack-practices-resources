"""Flask wiring: decorator that applies a RedisTokenBucket per endpoint.

Run Redis first: docker compose up -d redis
Then: flask --app examples.flask_example run
"""

import hashlib

import redis
from flask import Flask, jsonify, request
from werkzeug.middleware.proxy_fix import ProxyFix

from token_bucket_redis import RedisTokenBucket

app = Flask(__name__)
# x_for must match exactly the number of trusted proxies in front of the app.
# Without this, remote_addr is the proxy itself and every client shares one
# bucket; with x_for too permissive, clients can spoof X-Forwarded-For and
# mint a fresh bucket per request.
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)
pool = redis.Redis.from_url("redis://localhost:6379/0", decode_responses=True)


def client_identity():
    api_key = request.headers.get("X-API-Key")
    if api_key:
        # Never store raw API keys in Redis: the hash is enough to partition.
        return "key:" + hashlib.sha256(api_key.encode()).hexdigest()[:16]
    return "ip:" + request.remote_addr


def rate_limited(scope, capacity, refill_rate, cost=1):
    bucket = RedisTokenBucket(pool, capacity, refill_rate, scope=scope)

    def decorator(view):
        def wrapper(*args, **kwargs):
            decision = bucket.check(client_identity(), cost=cost)
            if not decision.allowed:
                body = {
                    "type": "https://iana.org/assignments/http-problem-types#quota-exceeded",
                    "title": "Request cannot be satisfied as assigned quota has been exceeded",
                    "status": 429,
                    "violated-policies": ["default"],
                }
                response = jsonify(body)
                response.status_code = 429
                response.content_type = "application/problem+json"
                response.headers["Retry-After"] = str(decision.retry_after)
                response.headers["RateLimit-Policy"] = decision.policy_header
                response.headers["RateLimit"] = decision.state_header
                return response
            response = view(*args, **kwargs)
            response.headers["RateLimit-Policy"] = decision.policy_header
            response.headers["RateLimit"] = decision.state_header
            return response

        wrapper.__name__ = view.__name__
        return wrapper

    return decorator


@app.get("/search")
@rate_limited(scope="search", capacity=5, refill_rate=5 / 60)
def search():
    return jsonify({"results": []})


@app.get("/expensive-report")
@rate_limited(scope="report", capacity=20, refill_rate=20 / 60, cost=5)
def expensive_report():
    return jsonify({"report": "queued"})
