"""Small FastAPI service implementing the guide's REST contract.

The service is intentionally tiny, but the wire behavior is real: validation
errors, idempotent replay, conditional reads and writes, cursor pagination,
rate-limit headers, deprecation headers, and request IDs.
"""

import base64
import hashlib
import json
import time
import uuid
from collections.abc import Callable

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

ORDER_ID = "ord_789"
INITIAL_ETAG = '"ord789-v1"'
UPDATED_ETAG = '"ord789-v2"'
KEY_TTL_SECONDS = 24 * 3600
RATE_LIMIT = 2
RATE_WINDOW_SECONDS = 60


def create_app(clock: Callable[[], float] = time.time) -> FastAPI:
    app = FastAPI(title="Orders API", version="1.0.0")
    idempotency_store: dict[str, dict] = {}
    rate_counts: dict[tuple[str, int], int] = {}
    orders = {
        ORDER_ID: {
            "id": ORDER_ID,
            "status": "pending",
            "total": 59.98,
            "created_at": "2026-07-11T14:30:00Z",
        }
    }
    etags = {ORDER_ID: INITIAL_ETAG}
    users = [{"id": f"usr_{i:03d}", "email": f"user{i}@example.com"} for i in range(1, 51)]

    def request_id(request: Request) -> str:
        return getattr(request.state, "request_id", "unknown")

    def error_response(
        request: Request,
        status: int,
        code: str,
        message: str,
        field: str | None = None,
    ) -> JSONResponse:
        error = {
            "code": code,
            "message": message,
            "documentation_url": f"https://docs.example.com/errors/{code}",
            "trace_id": request_id(request),
        }
        if field:
            error["field"] = field
        return JSONResponse(status_code=status, content={"error": error})

    def encode_cursor(last_id: str) -> str:
        return base64.urlsafe_b64encode(json.dumps({"last_id": last_id}).encode()).decode()

    def decode_cursor(cursor: str) -> str | None:
        return json.loads(base64.urlsafe_b64decode(cursor)).get("last_id")

    def canonical_body_hash(body: bytes) -> str:
        try:
            canonical = json.dumps(json.loads(body), sort_keys=True, separators=(",", ":")).encode()
        except ValueError:
            canonical = body
        return hashlib.sha256(canonical).hexdigest()

    @app.middleware("http")
    async def request_id_middleware(request: Request, call_next):
        request.state.request_id = request.headers.get("x-request-id", str(uuid.uuid4()))
        response = await call_next(request)
        response.headers.setdefault("X-Request-ID", request.state.request_id)
        return response

    @app.post("/v1/users")
    async def create_user(request: Request):
        payload = await request.json()
        email = payload.get("email")
        if not email:
            return error_response(request, 422, "MISSING_FIELD", "Field 'email' is required.", field="email")
        if "@" not in email:
            return error_response(request, 422, "INVALID_EMAIL", "The email format is invalid.", field="email")
        user = {"id": "usr_001", "email": email}
        return JSONResponse(status_code=201, content=user, headers={"Location": "/v1/users/usr_001"})

    @app.post("/v1/orders")
    async def create_order(request: Request):
        key = request.headers.get("idempotency-key")
        body = await request.body()
        body_hash = canonical_body_hash(body)

        if key and key in idempotency_store:
            record = idempotency_store[key]
            if clock() - record["created_at"] > KEY_TTL_SECONDS:
                del idempotency_store[key]
            elif record["body_hash"] != body_hash:
                return error_response(request, 409, "IDEMPOTENCY_MISMATCH", "Same idempotency key with a different body.")
            else:
                return JSONResponse(
                    status_code=record["status"],
                    content=record["response"],
                    headers=record["headers"],
                )

        order = dict(orders[ORDER_ID])
        headers = {"Location": f"/v1/orders/{ORDER_ID}", "ETag": etags[ORDER_ID]}
        if key:
            idempotency_store[key] = {
                "body_hash": body_hash,
                "status": 201,
                "response": order,
                "headers": headers,
                "created_at": clock(),
            }
        return JSONResponse(status_code=201, content=order, headers=headers)

    @app.get("/v1/orders/{order_id}")
    async def get_order(order_id: str, request: Request):
        if order_id not in orders:
            return error_response(request, 404, "ORDER_NOT_FOUND", "The order does not exist.")
        headers = {"ETag": etags[order_id], "Cache-Control": "private, max-age=60"}
        if request.headers.get("if-none-match") == etags[order_id]:
            return Response(status_code=304, headers=headers)
        return JSONResponse(content=orders[order_id], headers=headers)

    @app.patch("/v1/orders/{order_id}")
    async def patch_order(order_id: str, request: Request):
        if order_id not in orders:
            return error_response(request, 404, "ORDER_NOT_FOUND", "The order does not exist.")
        if request.headers.get("if-match") != etags[order_id]:
            return error_response(
                request,
                412,
                "ETAG_MISMATCH",
                "The order changed after you read it. Refresh it and retry the update.",
            )
        payload = await request.json()
        if "status" in payload:
            orders[order_id]["status"] = payload["status"]
        etags[order_id] = UPDATED_ETAG
        return JSONResponse(content=orders[order_id], headers={"ETag": etags[order_id]})

    @app.get("/v1/users")
    async def list_users(request: Request, cursor: str | None = None, limit: int = 20):
        if limit < 1 or limit > 100:
            return error_response(request, 422, "INVALID_LIMIT", "Limit must be between 1 and 100.", field="limit")
        start = 0
        if cursor:
            last_id = decode_cursor(cursor)
            start = next((i + 1 for i, user in enumerate(users) if user["id"] == last_id), 0)
        page = users[start : start + limit]
        next_cursor = encode_cursor(page[-1]["id"]) if page and start + limit < len(users) else None
        return {"data": page, "next_cursor": next_cursor}

    @app.get("/v1/rate-limited")
    async def rate_limited(request: Request):
        client = request.headers.get("x-api-key", "anonymous")
        now = clock()
        window_start = int(now // RATE_WINDOW_SECONDS) * RATE_WINDOW_SECONDS
        counter_key = (client, window_start)
        count = rate_counts.get(counter_key, 0) + 1
        rate_counts[counter_key] = count
        reset = window_start + RATE_WINDOW_SECONDS
        remaining = max(RATE_LIMIT - count, 0)
        headers = {
            "X-RateLimit-Limit": str(RATE_LIMIT),
            "X-RateLimit-Remaining": str(remaining),
            "X-RateLimit-Reset": str(reset),
        }
        if count > RATE_LIMIT:
            retry_after = max(1, int(reset - now))
            response = error_response(request, 429, "RATE_LIMITED", "Too many requests.")
            for name, value in {**headers, "Retry-After": str(retry_after)}.items():
                response.headers[name] = value
            return response
        return JSONResponse(content={"data": []}, headers=headers)

    @app.get("/v1/legacy-users")
    async def legacy_users():
        return JSONResponse(
            content={"data": users[:2], "next_cursor": None},
            headers={
                "Deprecation": "@1783728000",
                "Sunset": "Thu, 31 Dec 2026 23:59:59 GMT",
                "Link": '</v2/users>; rel="successor-version"',
            },
        )

    return app


app = create_app()
