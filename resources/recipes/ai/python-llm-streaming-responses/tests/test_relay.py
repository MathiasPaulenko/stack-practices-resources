"""Integration tests for the relay endpoint.

These tests run the real FastAPI app and the real OpenAI SDK client, pointed at
a local fake upstream over HTTP. They validate the application-level SSE
contract: event names, ordering, usage payload, terminal semantics and error
mapping for incomplete/failed responses.
"""

import json
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

ROOT = Path(__file__).parent.parent
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
if not PYTHON.exists():
    PYTHON = Path(sys.executable)


def free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


@pytest.fixture(scope="module")
def stack(tmp_path_factory):
    """Start the fake upstream and the relay as subprocesses."""
    tmp = tmp_path_factory.mktemp("stack")
    upstream_port = free_port()
    relay_port = free_port()
    log_path = tmp / "upstream-log.jsonl"

    env = dict(os.environ)
    env["UPSTREAM_LOG"] = str(log_path)
    upstream = subprocess.Popen(
        [str(PYTHON), "-m", "uvicorn", "fake_upstream:app", "--port", str(upstream_port), "--log-level", "warning"],
        cwd=ROOT, env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    relay_env = dict(os.environ)
    relay_env["OPENAI_BASE_URL"] = f"http://127.0.0.1:{upstream_port}/v1"
    relay_env["OPENAI_API_KEY"] = "fake"
    relay = subprocess.Popen(
        [str(PYTHON), "-m", "uvicorn", "server:app", "--port", str(relay_port), "--log-level", "warning"],
        cwd=ROOT, env=relay_env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )

    deadline = time.time() + 15
    while time.time() < deadline:
        try:
            httpx.get(f"http://127.0.0.1:{relay_port}/docs", timeout=1)
            break
        except httpx.TransportError:
            time.sleep(0.2)
    else:
        upstream.kill()
        relay.kill()
        pytest.fail("relay did not start")

    yield {"port": relay_port, "log": log_path}

    relay.terminate()
    upstream.terminate()
    for proc in (relay, upstream):
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def parse_sse(body: str):
    events = []
    for frame in body.replace("\r\n", "\n").split("\n\n"):
        if not frame.strip():
            continue
        ev = {"event": "message", "data": "", "id": None, "comment": False}
        data_lines = []
        for line in frame.split("\n"):
            if line.startswith(":"):
                ev["comment"] = True
            elif line.startswith("event:"):
                ev["event"] = line[6:].strip()
            elif line.startswith("data:"):
                data_lines.append(line[5:].strip())
            elif line.startswith("id:"):
                ev["id"] = line[3:].strip()
        ev["data"] = "\n".join(data_lines)
        events.append(ev)
    return events


def post_stream(port: int, message: str, timeout: float = 20) -> tuple[httpx.Response, str]:
    with httpx.Client() as client:
        with client.stream(
            "POST", f"http://127.0.0.1:{port}/chat/stream",
            json={"message": message}, timeout=timeout,
        ) as resp:
            body = "".join(resp.iter_text())
            headers = dict(resp.headers)
    return headers, body


def test_complete_stream_contract(stack):
    headers, body = post_stream(stack["port"], "hello")
    events = parse_sse(body)
    names = [e["event"] for e in events if not e["comment"]]

    assert names[0] == "started"
    assert names[-1] == "completed"
    assert "usage" in names
    assert names.count("token") == 12

    usage = json.loads(events[names.index("usage")]["data"])
    assert usage["output_tokens"] == 12
    assert usage["total_tokens"] == usage["input_tokens"] + usage["output_tokens"]

    tokens = [json.loads(e["data"])["text"] for e in events if e["event"] == "token"]
    assert "".join(tokens) == "".join(f"tok{i} " for i in range(12))

    # ids are present and monotonically increasing for token events
    ids = [int(e["id"]) for e in events if e["event"] == "token"]
    assert ids == sorted(ids)

    assert headers.get("x-accel-buffering") == "no"
    assert "no-cache" in headers.get("cache-control", "")
    assert headers.get("content-type", "").startswith("text/event-stream")


def test_incomplete_is_terminal_and_distinct(stack):
    _, body = post_stream(stack["port"], "please incomplete this")
    events = parse_sse(body)
    names = [e["event"] for e in events if not e["comment"]]
    assert names[-1] == "incomplete"
    assert "completed" not in names
    payload = json.loads(events[-1]["data"])
    assert payload["reason"] == "max_output_tokens"


def test_failed_maps_to_failed_event(stack):
    _, body = post_stream(stack["port"], "this will fail upstream")
    events = parse_sse(body)
    names = [e["event"] for e in events if not e["comment"]]
    assert names[-1] == "failed"
    payload = json.loads(events[-1]["data"])
    assert payload["code"] == "server_error"


def test_usage_event_precedes_completed(stack):
    _, body = post_stream(stack["port"], "hello")
    events = parse_sse(body)
    names = [e["event"] for e in events if not e["comment"]]
    assert names.index("usage") < names.index("completed")


def test_truncated_stream_maps_to_retryable_error(stack):
    """Upstream ending without a terminal event is an error, never silent success."""
    _, body = post_stream(stack["port"], "please truncate this")
    events = parse_sse(body)
    names = [e["event"] for e in events if not e["comment"]]
    assert names[-1] == "error"
    assert "completed" not in names
    payload = json.loads(events[-1]["data"])
    assert payload["code"] == "stream_interrupted"
    assert payload["retryable"] is True


def test_midstream_error_event_maps_to_error(stack):
    """A top-level error event from the provider terminates the stream as error."""
    _, body = post_stream(stack["port"], "trigger eventerror now")
    events = parse_sse(body)
    names = [e["event"] for e in events if not e["comment"]]
    assert names[-1] == "error"
    assert "completed" not in names
    payload = json.loads(events[-1]["data"])
    assert payload["code"] == "upstream_error"
