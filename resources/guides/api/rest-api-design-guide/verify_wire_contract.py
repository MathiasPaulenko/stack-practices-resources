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

from contract_app import INITIAL_ETAG, UPDATED_ETAG, create_app

RESULTS = Path(__file__).parent / "results" / "wire-contract.json"


class MutableClock:
    def __init__(self, now: float):
        self.now = now

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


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


def scenario(name, request, response, at_seconds=None):
    item = {"name": name, "request": request, "response": snapshot(response)}
    if at_seconds is not None:
        item["at_seconds"] = at_seconds
    return item


def main() -> None:
    clock = MutableClock(1782869400.0)
    client = TestClient(create_app(clock=clock))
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

    canonical_headers = {**idempotency_key, "X-Request-ID": "req_demo_order_canonical_replay"}
    reordered_body = '{"items":[{"quantity":2,"sku":"PROD-001"}],"customer_id":"usr_123"}'
    canonical_replay = client.post(
        "/v1/orders",
        content=reordered_body,
        headers={**canonical_headers, "Content-Type": "application/json"},
    )
    scenarios.append(
        scenario(
            "idempotent_replay_canonical_body",
            "Retry the same operation with reordered JSON bytes",
            canonical_replay,
        )
    )
    assert canonical_replay.status_code == 201
    assert canonical_replay.json() == first.json()
    assert canonical_replay.headers["location"] == first.headers["location"]

    mismatch_payload = {"customer_id": "usr_123", "items": [{"sku": "PROD-001", "quantity": 3}]}
    mismatch = client.post("/v1/orders", json=mismatch_payload, headers=mismatch_headers)
    scenarios.append(scenario("idempotency_mismatch", "Reuse the same key with a different body", mismatch))
    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "IDEMPOTENCY_MISMATCH"

    read = client.get("/v1/orders/ord_789", headers={"X-Request-ID": "req_demo_editor_a_read"})
    scenarios.append(scenario("read_order_with_etag", "Editor A reads GET /v1/orders/ord_789", read))
    assert read.status_code == 200
    assert read.headers["etag"] == INITIAL_ETAG

    second_read = client.get("/v1/orders/ord_789", headers={"X-Request-ID": "req_demo_editor_b_read"})
    scenarios.append(scenario("read_order_with_etag_second_editor", "Editor B reads the same order before either write", second_read))
    assert second_read.status_code == 200
    assert second_read.headers["etag"] == INITIAL_ETAG

    conditional = client.get(
        "/v1/orders/ord_789",
        headers={"If-None-Match": read.headers["etag"], "X-Request-ID": "req_demo_conditional_read"},
    )
    scenarios.append(scenario("conditional_read_304", "Repeat the GET with If-None-Match", conditional))
    assert conditional.status_code == 304
    assert conditional.content == b""
    assert conditional.headers["etag"] == INITIAL_ETAG

    successful_write = client.patch(
        "/v1/orders/ord_789",
        json={"status": "paid"},
        headers={"If-Match": INITIAL_ETAG, "X-Request-ID": "req_demo_successful_write"},
    )
    scenarios.append(
        scenario("conditional_write_success", "PATCH with the current If-Match tag", successful_write)
    )
    assert successful_write.status_code == 200
    assert successful_write.headers["etag"] != INITIAL_ETAG

    stale_write = client.patch(
        "/v1/orders/ord_789",
        json={"status": "shipped"},
        headers={"If-Match": INITIAL_ETAG, "X-Request-ID": "req_demo_stale_write"},
    )
    scenarios.append(scenario("conditional_write_412", "Retry the older write after another editor updated the order", stale_write))
    assert stale_write.status_code == 412
    assert stale_write.json()["error"]["code"] == "ETAG_MISMATCH"

    after_stale = client.get("/v1/orders/ord_789", headers={"X-Request-ID": "req_demo_after_stale_read"})
    scenarios.append(scenario("read_order_after_stale_write", "Read the order after the rejected stale write", after_stale))
    assert after_stale.status_code == 200
    assert after_stale.headers["etag"] == UPDATED_ETAG
    assert after_stale.json()["status"] == "paid"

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
    clock.advance(10)
    second_limited = client.get("/v1/rate-limited", headers={**rate_headers, "X-Request-ID": "req_demo_rate_two"})
    clock.advance(10)
    rejected = client.get("/v1/rate-limited", headers={**rate_headers, "X-Request-ID": "req_demo_rate_rejected"})
    scenarios.append(scenario("rate_limit_first", "First request at the start of a two-request demo window", first_limited, at_seconds=0))
    scenarios.append(scenario("rate_limit_second", "Second request ten seconds later in the same window", second_limited, at_seconds=10))
    scenarios.append(scenario("rate_limit_rejected", "Third request twenty seconds into the same window", rejected, at_seconds=20))
    assert first_limited.status_code == 200
    assert second_limited.status_code == 200
    assert rejected.status_code == 429
    assert rejected.headers["retry-after"] == "40"
    assert rejected.headers["x-ratelimit-remaining"] == "0"

    clock.advance(41)
    recovered = client.get(
        "/v1/rate-limited",
        headers={**rate_headers, "X-Request-ID": "req_demo_rate_after_reset"},
    )
    scenarios.append(scenario("rate_limit_after_reset", "First request after the documented reset boundary", recovered, at_seconds=61))
    assert recovered.status_code == 200
    assert recovered.headers["x-ratelimit-remaining"] == "1"
    assert recovered.headers["x-ratelimit-reset"] == "1782869520"

    deprecated = client.get("/v1/legacy-users", headers={"X-Request-ID": "req_demo_deprecation"})
    scenarios.append(scenario("deprecated_endpoint", "GET /v1/legacy-users", deprecated))
    assert deprecated.status_code == 200
    assert deprecated.headers["deprecation"] == "@1783728000"
    assert "successor-version" in deprecated.headers["link"]

    payload = {
        "generated_by": "python verify_wire_contract.py",
        "service": "contract_app.py (FastAPI, deterministic demo clock starting at 1782869400.0 and advanced between rate-limit requests)",
        "scenarios": scenarios,
    }
    RESULTS.parent.mkdir(exist_ok=True)
    RESULTS.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {RESULTS} with {len(scenarios)} verified scenarios")


if __name__ == "__main__":
    main()
