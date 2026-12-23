import json

import httpx2
import pytest

from structured_extract import (
    StructuredExtractionError,
    extract_product_review,
)
from tests.mock_openai import (
    VALID_PAYLOAD,
    make_client,
    message_response,
    output_text_response,
    rate_limit_error,
    refusal_response,
)

SAMPLE_REVIEW = (
    "The headphones sound great and the battery lasts two work weeks. "
    "The case is bulky, but I would still recommend them."
)


def test_parse_sends_strict_json_schema_and_returns_typed_review():
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return httpx2.Response(200, json=output_text_response(VALID_PAYLOAD))

    client = make_client(handler)
    review = extract_product_review(client, SAMPLE_REVIEW, model="mock-model", max_output_tokens=400)

    assert review.rating == 5
    assert review.pros == ["sound quality", "battery life"]

    format_sent = requests[0]["text"]["format"]
    assert format_sent["type"] == "json_schema"
    assert format_sent["strict"] is True
    schema = format_sent["schema"]
    assert schema["additionalProperties"] is False
    assert schema["required"] == [
        "rating",
        "summary",
        "pros",
        "cons",
        "would_recommend",
    ]
    rating_integer_schema = schema["properties"]["rating"]["anyOf"][0]
    assert rating_integer_schema["minimum"] == 1
    assert rating_integer_schema["maximum"] == 5
    assert schema["properties"]["rating"]["anyOf"][1] == {"type": "null"}


def test_truncated_json_retries_once_with_a_larger_output_cap():
    requests = []
    token_caps = []

    def handler(request):
        requests.append(json.loads(request.content))
        token_caps.append(requests[-1]["max_output_tokens"])
        if len(requests) == 1:
            return httpx2.Response(200, json=output_text_response('{"rating": 5,'))
        return httpx2.Response(200, json=output_text_response(VALID_PAYLOAD))

    client = make_client(handler)
    review = extract_product_review(client, SAMPLE_REVIEW, model="mock-model", max_output_tokens=400)

    assert review.would_recommend is True
    assert token_caps == [400, 800]


def test_explicit_incomplete_response_retries_once():
    token_caps = []

    def handler(request):
        body = json.loads(request.content)
        token_caps.append(body["max_output_tokens"])
        if len(token_caps) == 1:
            return httpx2.Response(
                200,
                json=message_response(
                    [],
                    status="incomplete",
                    incomplete_reason="max_output_tokens",
                ),
            )
        return httpx2.Response(200, json=output_text_response(VALID_PAYLOAD))

    client = make_client(handler)
    review = extract_product_review(client, SAMPLE_REVIEW, model="mock-model", max_output_tokens=400)

    assert review.rating == 5
    assert token_caps == [400, 800]


def test_refusal_is_a_domain_error_and_is_not_retried():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx2.Response(200, json=refusal_response())

    client = make_client(handler)
    with pytest.raises(StructuredExtractionError) as exc_info:
        extract_product_review(client, SAMPLE_REVIEW, model="mock-model")

    assert exc_info.value.kind == "refusal"
    assert len(calls) == 1


def test_schema_invalid_output_is_not_retried():
    calls = []
    invalid_payload = dict(VALID_PAYLOAD, rating=9)

    def handler(request):
        calls.append(request)
        return httpx2.Response(200, json=output_text_response(invalid_payload))

    client = make_client(handler)
    with pytest.raises(StructuredExtractionError) as exc_info:
        extract_product_review(client, SAMPLE_REVIEW, model="mock-model")

    assert exc_info.value.kind == "schema_validation"
    assert len(calls) == 1


def test_missing_parsed_output_is_not_retried():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx2.Response(200, json=message_response([], status="completed"))

    client = make_client(handler)
    with pytest.raises(StructuredExtractionError) as exc_info:
        extract_product_review(client, SAMPLE_REVIEW, model="mock-model")

    assert exc_info.value.kind == "unparsed"
    assert len(calls) == 1


def test_persistent_rate_limit_becomes_a_transient_domain_error_after_sdk_retries():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx2.Response(429, json=rate_limit_error(), headers={"retry-after": "0"})

    client = make_client(handler, max_retries=1)
    with pytest.raises(StructuredExtractionError) as exc_info:
        extract_product_review(client, SAMPLE_REVIEW, model="mock-model")

    assert exc_info.value.kind == "transient_api"
    assert len(calls) == 2


def test_non_transient_api_status_is_not_retried():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx2.Response(400, json=rate_limit_error())

    client = make_client(handler, max_retries=2)
    with pytest.raises(StructuredExtractionError) as exc_info:
        extract_product_review(client, SAMPLE_REVIEW, model="mock-model")

    assert exc_info.value.kind == "api_error"
    assert "status 400" in str(exc_info.value)
    assert len(calls) == 1


@pytest.mark.parametrize("transport_error", [httpx2.ConnectError, httpx2.ReadTimeout])
def test_connection_and_timeout_failures_become_transient_domain_errors(transport_error):
    def handler(request):
        raise transport_error("offline transport failure", request=request)

    client = make_client(handler, max_retries=0)
    with pytest.raises(StructuredExtractionError) as exc_info:
        extract_product_review(client, SAMPLE_REVIEW, model="mock-model")

    assert exc_info.value.kind == "transient_api"


def test_sdk_transport_retry_recovers_from_one_rate_limit():
    calls = []

    def handler(request):
        calls.append(request)
        if len(calls) == 1:
            return httpx2.Response(429, json=rate_limit_error(), headers={"retry-after": "0"})
        return httpx2.Response(200, json=output_text_response(VALID_PAYLOAD))

    client = make_client(handler, max_retries=2)
    review = extract_product_review(client, SAMPLE_REVIEW, model="mock-model")

    assert review.summary == VALID_PAYLOAD["summary"]
    assert len(calls) == 2
