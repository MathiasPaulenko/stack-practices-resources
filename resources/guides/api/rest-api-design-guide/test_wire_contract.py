"""Regression tests for the integrated REST contract harness."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from contract_app import INITIAL_ETAG, UPDATED_ETAG, create_app


@pytest.fixture()
def client():
    return TestClient(create_app(clock=lambda: 1782869430.0))


def test_error_envelope_traces_request_id(client):
    response = client.post(
        "/v1/users",
        json={"email": "not-an-email"},
        headers={"X-Request-ID": "req_test_validation"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_EMAIL"
    assert response.json()["error"]["trace_id"] == "req_test_validation"
    assert response.headers["x-request-id"] == "req_test_validation"


def test_idempotent_replay_returns_same_response_and_headers(client):
    payload = {"customer_id": "usr_123", "items": [{"sku": "PROD-001", "quantity": 2}]}
    headers = {"Idempotency-Key": "test-key"}

    first = client.post("/v1/orders", json=payload, headers=headers)
    replay = client.post("/v1/orders", json=payload, headers=headers)

    assert first.status_code == replay.status_code == 201
    assert replay.json() == first.json()
    assert replay.headers["location"] == first.headers["location"]
    assert replay.headers["etag"] == first.headers["etag"]


def test_same_key_with_different_body_returns_409(client):
    headers = {"Idempotency-Key": "test-key"}
    first_payload = {"customer_id": "usr_123", "items": [{"sku": "PROD-001", "quantity": 2}]}
    different_payload = {"customer_id": "usr_123", "items": [{"sku": "PROD-001", "quantity": 3}]}

    assert client.post("/v1/orders", json=first_payload, headers=headers).status_code == 201
    mismatch = client.post("/v1/orders", json=different_payload, headers=headers)

    assert mismatch.status_code == 409
    assert mismatch.json()["error"]["code"] == "IDEMPOTENCY_MISMATCH"


def test_conditional_read_returns_304_with_etag(client):
    assert client.get("/v1/orders/ord_789").status_code == 200

    response = client.get("/v1/orders/ord_789", headers={"If-None-Match": INITIAL_ETAG})

    assert response.status_code == 304
    assert response.content == b""
    assert response.headers["etag"] == INITIAL_ETAG


def test_stale_if_match_returns_412_after_a_successful_write(client):
    first_write = client.patch(
        "/v1/orders/ord_789",
        json={"status": "paid"},
        headers={"If-Match": INITIAL_ETAG},
    )
    stale_write = client.patch(
        "/v1/orders/ord_789",
        json={"status": "shipped"},
        headers={"If-Match": INITIAL_ETAG},
    )

    assert first_write.status_code == 200
    assert first_write.headers["etag"] == UPDATED_ETAG
    assert stale_write.status_code == 412
    assert stale_write.json()["error"]["code"] == "ETAG_MISMATCH"

    after_stale = client.get("/v1/orders/ord_789")
    assert after_stale.headers["etag"] == UPDATED_ETAG
    assert after_stale.json()["status"] == "paid"


def test_cursor_pages_continue_at_the_next_record(client):
    first = client.get("/v1/users", params={"limit": 2})
    second = client.get("/v1/users", params={"limit": 2, "cursor": first.json()["next_cursor"]})

    assert [user["id"] for user in first.json()["data"]] == ["usr_001", "usr_002"]
    assert [user["id"] for user in second.json()["data"]] == ["usr_003", "usr_004"]


def test_collection_limit_is_bounded_with_the_error_envelope(client):
    response = client.get("/v1/users", params={"limit": 101})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_LIMIT"
    assert response.json()["error"]["field"] == "limit"


def test_idempotent_replay_uses_the_canonical_json_body(client):
    payload = {"customer_id": "usr_123", "items": [{"sku": "PROD-001", "quantity": 2}]}
    reordered = '{"items":[{"quantity":2,"sku":"PROD-001"}],"customer_id":"usr_123"}'
    headers = {"Idempotency-Key": "canonical-key"}

    first = client.post("/v1/orders", json=payload, headers=headers)
    replay = client.post(
        "/v1/orders",
        content=reordered,
        headers={**headers, "Content-Type": "application/json"},
    )

    assert first.status_code == replay.status_code == 201
    assert replay.json() == first.json()
    assert replay.headers["location"] == first.headers["location"]


def test_rate_limiter_rejects_third_request_in_window(client):
    headers = {"X-Api-Key": "demo-client"}

    assert client.get("/v1/rate-limited", headers=headers).status_code == 200
    assert client.get("/v1/rate-limited", headers=headers).status_code == 200
    rejected = client.get("/v1/rate-limited", headers=headers)

    assert rejected.status_code == 429
    assert rejected.headers["retry-after"] == "30"
    assert rejected.headers["x-ratelimit-remaining"] == "0"

def test_rate_limiter_accepts_requests_after_the_reset_boundary():
    class Clock:
        def __init__(self):
            self.now = 1782869400.0

        def __call__(self):
            return self.now

    clock = Clock()
    timed_client = TestClient(create_app(clock=clock))
    headers = {"X-Api-Key": "demo-client"}

    assert timed_client.get("/v1/rate-limited", headers=headers).status_code == 200
    clock.now += 10
    assert timed_client.get("/v1/rate-limited", headers=headers).status_code == 200
    clock.now += 10
    rejected = timed_client.get("/v1/rate-limited", headers=headers)
    clock.now += 41
    recovered = timed_client.get("/v1/rate-limited", headers=headers)

    assert rejected.status_code == 429
    assert rejected.headers["retry-after"] == "40"
    assert recovered.status_code == 200
    assert recovered.headers["x-ratelimit-remaining"] == "1"
    assert recovered.headers["x-ratelimit-reset"] == "1782869520"


def test_openapi_fragment_documents_the_verified_wire_contract():
    from verify_openapi_alignment import collect_checks

    checks = collect_checks()

    assert len(checks) == 14
    assert all(check["passed"] for check in checks)


def test_rate_limit_evidence_svg_is_generated_from_the_transcript(tmp_path):
    from render_rate_limit_evidence import render_all

    written = render_all(Path("results/wire-contract.json"), tmp_path)

    assert len(written) == 4
    desktop = (tmp_path / "rest-api-rate-limit-window.svg").read_text(encoding="utf-8")
    mobile_es = (tmp_path / "rest-api-rate-limit-window-mobile.es.svg").read_text(encoding="utf-8")
    assert "20 s · 429 rejected" in desktop
    assert "Retry-After: 40 s" in desktop
    assert "req_demo_rate_after_reset" in mobile_es
    assert "ventana 1" in mobile_es
    assert 'x="860" y="177"' in desktop

    for path in written:
        svg = path.read_text(encoding="utf-8")
        height = float(re.search(r'<svg[^>]* height="(\d+)"', svg).group(1))
        text_baseline_offsets = [
            float(value)
            for value in re.findall(r'<text[^>]* y="([\d.]+)"', svg)
        ]
        assert all(y <= height - 10 for y in text_baseline_offsets)

