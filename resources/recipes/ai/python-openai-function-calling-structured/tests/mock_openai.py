"""Shared mock Responses API transport for offline tests."""
import json

import httpx2
from openai import OpenAI

VALID_PAYLOAD = {
    "rating": 5,
    "summary": "Excellent sound and battery, despite a bulky case.",
    "pros": ["sound quality", "battery life"],
    "cons": ["bulky case"],
    "would_recommend": True,
}


def message_response(
    content: list[dict],
    *,
    status: str = "completed",
    incomplete_reason: str | None = None,
) -> dict:
    body = {
        "id": "resp_mock",
        "object": "response",
        "created_at": 1,
        "status": status,
        "model": "mock-model",
        "output": [
            {
                "id": "msg_mock",
                "type": "message",
                "status": "completed",
                "role": "assistant",
                "content": content,
            }
        ],
        "parallel_tool_calls": True,
        "tool_choice": "auto",
        "tools": [],
    }
    if incomplete_reason:
        body["incomplete_details"] = {"reason": incomplete_reason}
    return body


def output_text_response(payload: dict | str, **kwargs) -> dict:
    text = payload if isinstance(payload, str) else json.dumps(payload)
    return message_response(
        [{"type": "output_text", "text": text, "annotations": []}],
        **kwargs,
    )


def refusal_response(text: str = "I cannot help with that request.") -> dict:
    return message_response([{"type": "refusal", "refusal": text}])


def rate_limit_error() -> dict:
    return {
        "error": {
            "message": "rate limited",
            "type": "rate_limit_error",
            "param": None,
            "code": "rate_limit_exceeded",
        }
    }


def make_client(handler, *, max_retries: int = 2) -> OpenAI:
    transport = httpx2.MockTransport(handler)
    http_client = httpx2.Client(transport=transport, base_url="https://api.openai.com/v1")
    return OpenAI(api_key="offline-test-key", http_client=http_client, max_retries=max_retries)
