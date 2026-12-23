import json
import subprocess
import sys
from pathlib import Path

import httpx2

import examples.extract_review as extract_review_example
import examples.legacy_chat_parse as legacy_chat_parse
from tests.mock_openai import VALID_PAYLOAD, make_client, output_text_response

ROOT = Path(__file__).resolve().parents[1]


def test_extract_review_example_prints_typed_fields(monkeypatch, capsys):
    def handler(request):
        return httpx2.Response(200, json=output_text_response(VALID_PAYLOAD))

    monkeypatch.setattr(extract_review_example, "build_client", lambda: make_client(handler))

    extract_review_example.main()

    assert capsys.readouterr().out.splitlines() == [
        "Rating: 5/5",
        "Summary: Excellent sound and battery, despite a bulky case.",
        "Pros: sound quality, battery life",
        "Cons: bulky case",
        "Recommended: True",
    ]


def test_offline_probe_output_matches_versioned_transcript():
    result = subprocess.run(
        [sys.executable, "-m", "examples.offline_probe"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )

    expected = (ROOT / "results" / "offline-probe.txt").read_text(encoding="utf-8")
    assert result.stdout == expected


def test_legacy_chat_parse_sends_strict_schema_and_parses():
    requests = []
    chat_body = {
        "id": "chatcmpl_mock",
        "object": "chat.completion",
        "created": 1,
        "model": "mock-model",
        "choices": [
            {
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": json.dumps(VALID_PAYLOAD),
                    "refusal": None,
                },
                "finish_reason": "stop",
            }
        ],
    }

    def handler(request):
        requests.append(json.loads(request.content))
        return httpx2.Response(200, json=chat_body)

    review = legacy_chat_parse.parse_review_legacy(
        make_client(handler),
        "The sound is excellent, but the case is bulky.",
        model="mock-model",
    )

    assert review.rating == 5
    response_format = requests[0]["response_format"]
    assert response_format["type"] == "json_schema"
    assert response_format["json_schema"]["strict"] is True
    assert response_format["json_schema"]["schema"]["additionalProperties"] is False


def test_offline_probe_writes_versioned_strict_request_capture():
    subprocess.run(
        [sys.executable, "-m", "examples.offline_probe"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )

    capture = json.loads((ROOT / "results" / "strict-request.json").read_text(encoding="utf-8"))
    assert capture["model"] == "gpt-6.3-astra"
    format_sent = capture["text"]["format"]
    assert format_sent["type"] == "json_schema"
    assert format_sent["strict"] is True
    assert format_sent["schema"]["additionalProperties"] is False
