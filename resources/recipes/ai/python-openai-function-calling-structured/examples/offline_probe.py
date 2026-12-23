"""Offline probe of the exact Responses API payloads and failure branches."""
import json
from pathlib import Path

import httpx2
from pydantic import BaseModel, Field

from structured_extract import (
    DEFAULT_MODEL,
    StructuredExtractionError,
    extract_product_review,
    extract_structured,
)
from tests.mock_openai import (
    VALID_PAYLOAD,
    make_client,
    message_response,
    output_text_response,
    rate_limit_error,
    refusal_response,
)

SAMPLE_TEXT = "The sound is excellent and the battery lasts weeks, but the case is bulky."


class LegacyProductReview(BaseModel):
    rating: int | None = Field(ge=1, le=5)
    summary: str
    pros: list[str]
    cons: list[str]
    would_recommend: bool


def run_scenario(bodies: list[tuple[int, dict]], *, use_legacy_schema: bool = False):
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        status, body = bodies[min(len(requests) - 1, len(bodies) - 1)]
        return httpx2.Response(status, json=body)

    client = make_client(handler)
    try:
        if use_legacy_schema:
            result = extract_structured(
                client,
                SAMPLE_TEXT,
                LegacyProductReview,
                instructions="Extract the review.",
                model=DEFAULT_MODEL,
                max_output_tokens=400,
            )
        else:
            result = extract_product_review(
                client,
                SAMPLE_TEXT,
                model=DEFAULT_MODEL,
                max_output_tokens=400,
            )
        outcome = "parsed"
        assert result is not None
    except StructuredExtractionError as exc:
        outcome = exc.kind
    return requests, outcome


def _json_bool(value: bool) -> str:
    return str(value).lower()


def main() -> None:
    success = output_text_response(VALID_PAYLOAD)

    requests, outcome = run_scenario([(200, success)])
    strict_request = requests[0]
    format_sent = strict_request["text"]["format"]
    schema = format_sent["schema"]
    rating_variants = schema["properties"]["rating"]["anyOf"]
    print("strict request probe")
    print(f"strict: {_json_bool(format_sent['strict'])}")
    print(f"additionalProperties: {_json_bool(schema['additionalProperties'])}")
    print(f"required: {', '.join(schema['required'])}")
    nullable = len(rating_variants) == 2 and rating_variants[1] == {"type": "null"}
    print(f"rating nullable: {_json_bool(nullable)}")
    print(
        "rating range: "
        f"{rating_variants[0]['minimum']}..{rating_variants[0]['maximum']}"
    )
    print(f"success outcome: {outcome}")

    requests, outcome = run_scenario(
        [(200, output_text_response('{"rating": 5,')), (200, success)]
    )
    caps = [request["max_output_tokens"] for request in requests]
    print(f"truncated json retry: attempts={len(requests)} caps={','.join(map(str, caps))} outcome={outcome}")

    incomplete = message_response(
        [], status="incomplete", incomplete_reason="max_output_tokens"
    )
    requests, outcome = run_scenario([(200, incomplete), (200, success)])
    caps = [request["max_output_tokens"] for request in requests]
    print(f"explicit incomplete retry: attempts={len(requests)} caps={','.join(map(str, caps))} outcome={outcome}")

    requests, outcome = run_scenario([(200, refusal_response())])
    print(f"refusal: kind={outcome} attempts={len(requests)}")

    invalid_payload = dict(VALID_PAYLOAD, rating=9)
    requests, outcome = run_scenario([(200, output_text_response(invalid_payload))])
    print(f"schema invalid: kind={outcome} attempts={len(requests)}")

    rate_limited = rate_limit_error()
    requests, outcome = run_scenario([(429, rate_limited), (200, success)])
    print(f"rate limit: sends={len(requests)} outcome={outcome}")

    requests, outcome = run_scenario([(200, success)], use_legacy_schema=True)
    raw_schema = LegacyProductReview.model_json_schema()
    sent_schema = requests[0]["text"]["format"]["schema"]
    print("raw pydantic schema probe")
    print(f"raw additionalProperties: {raw_schema.get('additionalProperties', 'absent')}")
    print(f"sent additionalProperties: {_json_bool(sent_schema['additionalProperties'])}")

    results_dir = Path(__file__).resolve().parents[1] / "results"
    results_dir.mkdir(exist_ok=True)
    (results_dir / "strict-request.json").write_text(
        json.dumps(strict_request, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
