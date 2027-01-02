"""Deterministic fake of the OpenAI Responses API streaming endpoint.

Serves POST /v1/responses with stream=True semantics over SSE. Behavior is
controlled by markers in the input text:

- plain text      -> 12 token deltas, ~120 ms apart, then response.completed
- contains "long"    -> 40 token deltas, ~150 ms apart (used for cancellation)
- contains "silent"  -> first token after SILENCE_SECONDS of silence (heartbeat test)
- contains "incomplete" -> ends with response.incomplete instead of completed
- contains "fail"  -> ends with response.failed
- contains "truncate" -> stream just ends after a few tokens, no terminal event
- contains "eventerror" -> emits a top-level error stream event, then ends

Every lifecycle event is appended as JSONL to the file in UPSTREAM_LOG.
"""

import asyncio
import json
import logging
import os
import time
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("fake-upstream")

app = FastAPI()

UPSTREAM_LOG = os.getenv("UPSTREAM_LOG", "results/upstream-log.jsonl")
SILENCE_SECONDS = float(os.getenv("UPSTREAM_SILENCE_SECONDS", "16.5"))
TOKEN_DELAY = float(os.getenv("UPSTREAM_TOKEN_DELAY", "0.12"))
LONG_TOKEN_DELAY = float(os.getenv("UPSTREAM_LONG_TOKEN_DELAY", "0.15"))


def log(event: str, **fields: Any) -> None:
    record = {"event": event, "ts": time.time(), **fields}
    os.makedirs(os.path.dirname(UPSTREAM_LOG) or ".", exist_ok=True)
    with open(UPSTREAM_LOG, "a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")
    logger.info(json.dumps(record))


def sse_frame(payload: dict[str, Any], event_id: int) -> str:
    return f"id: {event_id}\nevent: {payload['type']}\ndata: {json.dumps(payload)}\n\n"


def response_shell(status: str, usage: dict[str, Any] | None) -> dict[str, Any]:
    return {
        "id": "resp_fake",
        "object": "response",
        "created_at": 1767312000,
        "model": "gpt-4o-mini",
        "status": status,
        "output": [],
        "parallel_tool_calls": True,
        "tool_choice": "auto",
        "tools": [],
        "usage": usage,
    }


def usage_payload(input_tokens: int, output_tokens: int) -> dict[str, Any]:
    return {
        "input_tokens": input_tokens,
        "input_tokens_details": {"cached_tokens": 0, "cache_write_tokens": 0},
        "output_tokens": output_tokens,
        "output_tokens_details": {"reasoning_tokens": 0},
        "total_tokens": input_tokens + output_tokens,
    }


@app.post("/v1/responses")
async def responses(request: Request):
    body = await request.json()
    text = body.get("input") or ""
    if isinstance(text, list):
        text = json.dumps(text)

    if "long" in text:
        token_count, delay = 40, LONG_TOKEN_DELAY
    else:
        token_count, delay = 12, TOKEN_DELAY

    async def generate():
        seq = 0
        log("upstream_request", tokens=token_count, markers=text[:40])

        def emit(payload: dict[str, Any]) -> str:
            nonlocal seq
            seq += 1
            payload.setdefault("sequence_number", seq)
            return sse_frame(payload, seq)

        yield emit({"type": "response.created", "response": response_shell("in_progress", None)})

        if "silent" in text:
            log("upstream_silence_start", seconds=SILENCE_SECONDS)
            await asyncio.sleep(SILENCE_SECONDS)
            log("upstream_silence_end")

        emitted = 0
        try:
            for i in range(token_count):
                await asyncio.sleep(delay)
                emitted += 1
                yield emit({
                    "type": "response.output_text.delta",
                    "content_index": 0,
                    "delta": f"tok{i} ",
                    "item_id": "msg_1",
                    "logprobs": [],
                    "output_index": 0,
                })
                log("upstream_token", index=i)

            usage = usage_payload(input_tokens=12, output_tokens=token_count)
            if "truncate" in text:
                log("upstream_truncated", tokens_emitted=emitted)
                return
            if "eventerror" in text:
                yield emit({
                    "type": "error",
                    "code": "server_error",
                    "message": "simulated mid-stream error event",
                    "param": None,
                })
                log("upstream_terminal", kind="error_event", tokens_emitted=emitted)
                return
            if "incomplete" in text:
                shell = response_shell("incomplete", usage)
                shell["incomplete_details"] = {"reason": "max_output_tokens"}
                yield emit({"type": "response.incomplete", "response": shell})
                log("upstream_terminal", kind="incomplete", tokens_emitted=emitted)
            elif "fail" in text:
                shell = response_shell("failed", None)
                shell["error"] = {"code": "server_error", "message": "simulated upstream failure"}
                yield emit({"type": "response.failed", "response": shell})
                log("upstream_terminal", kind="failed", tokens_emitted=emitted)
            else:
                shell = response_shell("completed", usage)
                yield emit({"type": "response.completed", "response": shell})
                log("upstream_terminal", kind="completed", tokens_emitted=emitted)
        except asyncio.CancelledError:
            log("upstream_cancelled", tokens_emitted=emitted, tokens_total=token_count)
            raise
        finally:
            log("upstream_generator_closed", tokens_emitted=emitted)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
