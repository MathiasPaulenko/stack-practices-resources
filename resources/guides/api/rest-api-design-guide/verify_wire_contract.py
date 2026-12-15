"""Generate the verified wire transcript used by the REST API design guide.

Run from this directory:

    python verify_wire_contract.py

The script exercises the real FastAPI app with a deterministic clock and writes
results/wire-contract.json. Assertions fail the run if any contract behavior
regresses.
"""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from contract_app import INITIAL_ETAG, create_app

RESULTS = Path(__file__).parent / "results" / "wire-contract.json"
HEADERS = {
    "cache-control",
    "content-type",
    "deprecation",
    "etag",
    "link",
    "location",
    "retry-after",
    "sunset",
    "x-ratelimit-limit",
    "x-ratelimit-remaining",
    "x-ratelimit-reset",
    "x-request-id",
}


def snapshot(response):
    try:
        body = response.json() if response.content else None
    except json.JSONDecodeError:
        body = response.text
    return {
        "status": response.status_code,
        "headers": {name: value for name, value in response.headers.items() if name in HEADERS},
        "body": body,
    }


def scenario(name, request, response):
    return {"name": name, "request": request, "response": snapshot(response)}


def main() -> None:
    client = TestClient(create_app(clock=lambda: 1782869430.0))
    scenarios = []

    response = client.post(
        "/v1/users",
        json={"email": "not-an-email"},
        headers={"X-Request-ID": "req_demo_validation"},
    )
    scenarios.append(scenario("validation_error_envelope", "POST /v1/users with an invalid email", response))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_EMAIL"
    assert response.json()["error"]["trace_id"] == "req_demo_validation"

    order_payload = {"customer_id": "usr_123", "items": [{"sku": "PROD-001", "quantity": 2}]}
    idempotency_key = {"Idempotency-Key": "550e8400-e29b-41d4-a716-446655440000"}
    first_headers = {**idempotency_key, "X-Request-ID": "req_demo_order_create"}
    replay_headers = {**idempotency_key, "X-Request-ID": "req_demo_order_retry"}
    mismatch_headers = {**idempotency_key, "X-Request-ID": "req_demo_order_mismatch"}
    first = client.post("/v1/orders", json=order_payload, headers=first_headers)
    scenarios.append(scenario("create_order", "POST /v1/orders with Idempotency-Key", first))
    assert first.status_code == 201
    assert first.headers["location"] == "/v1/orders/ord_789"
    assert first.headers["etag"] == INITIAL_ETAG

    replay = client.post("/v1/orders", json=order_payload, headers=replay_headers)
    scenarios.append(scenario("idempotent_replay", "Retry the same POST with the same key and body", replay))
    assert replay.status_code == 201
    assert replay.json() == first.json()
    assert replay.headers["location"] == first.headers["location"]
    assert replay.headers["etag"] == first.headers["etag"]

    mismatch_payload = {"customer_id": "usr_123", "items": [{"sku": "PROD-001", "quantity": 3}]}
    mismatch = client.post("/v1/orders", json=mismatch_payload, headers=mismatch_headers)
    scenarios.append(scenario("idempotency_mismatch", "Reuse the same key with a different body", mismatch))
    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "IDEMPOTENCY_MISMATCH"

    read = client.get("/v1/orders/ord_789", headers={"X-Request-ID": "req_demo_read"})
    scenarios.append(scenario("read_order_with_etag", "GET /v1/orders/ord_789", read))
    assert read.status_code == 200
    assert read.headers["etag"] == INITIAL_ETAG

    conditional = client.get(
        "/v1/orders/ord_789",
        headers={"If-None-Match": read.headers["etag"], "X-Request-ID": "req_demo_conditional_read"},
    )
    scenarios.append(scenario("conditional_read_304", "Repeat the GET with If-None-Match", conditional))
    assert conditional.status_code == 304
    assert conditional.content == b""
    assert conditional.headers["etag"] == INITIAL_ETAG

    stale_write = client.patch(
        "/v1/orders/ord_789",
        json={"status": "paid"},
        headers={"If-Match": '"stale-version"', "X-Request-ID": "req_demo_stale_write"},
    )
    scenarios.append(scenario("conditional_write_412", "PATCH with an If-Match tag that no longer matches", stale_write))
    assert stale_write.status_code == 412
    assert stale_write.json()["error"]["code"] == "ETAG_MISMATCH"

    page_one = client.get("/v1/users", params={"limit": 2}, headers={"X-Request-ID": "req_demo_page_one"})
    scenarios.append(scenario("cursor_page_one", "GET /v1/users?limit=2", page_one))
    assert page_one.status_code == 200
    assert page_one.json()["data"][0]["id"] == "usr_001"
    assert page_one.json()["next_cursor"]

    cursor = page_one.json()["next_cursor"]
    page_two = client.get(
        "/v1/users",
        params={"limit": 2, "cursor": cursor},
        headers={"X-Request-ID": "req_demo_page_two"},
    )
    scenarios.append(scenario("cursor_page_two", "GET /v1/users?limit=2&cursor=<next_cursor>", page_two))
    assert page_two.status_code == 200
    assert page_two.json()["data"][0]["id"] == "usr_003"

    rate_headers = {"X-Api-Key": "demo-client"}
    first_limited = client.get("/v1/rate-limited", headers={**rate_headers, "X-Request-ID": "req_demo_rate_one"})
    second_limited = client.get("/v1/rate-limited", headers={**rate_headers, "X-Request-ID": "req_demo_rate_two"})
    rejected = client.get("/v1/rate-limited", headers={**rate_headers, "X-Request-ID": "req_demo_rate_rejected"})
    scenarios.append(scenario("rate_limit_first", "First request inside a two-request demo window", first_limited))
    scenarios.append(scenario("rate_limit_second", "Second request inside the same window", second_limited))
    scenarios.append(scenario("rate_limit_rejected", "Third request inside the same window", rejected))
    assert first_limited.status_code == 200
    assert second_limited.status_code == 200
    assert rejected.status_code == 429
    assert rejected.headers["retry-after"] == "30"
    assert rejected.headers["x-ratelimit-remaining"] == "0"

    deprecated = client.get("/v1/legacy-users", headers={"X-Request-ID": "req_demo_deprecation"})
    scenarios.append(scenario("deprecated_endpoint", "GET /v1/legacy-users", deprecated))
    assert deprecated.status_code == 200
    assert deprecated.headers["deprecation"] == "@1783728000"
    assert "successor-version" in deprecated.headers["link"]

    payload = {
        "generated_by": "python verify_wire_contract.py",
        "service": "contract_app.py (FastAPI, deterministic demo clock fixed at 1782869430.0)",
        "scenarios": scenarios,
    }
    RESULTS.parent.mkdir(exist_ok=True)
    RESULTS.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {RESULTS} with {len(scenarios)} verified scenarios")


if __name__ == "__main__":
    main()
