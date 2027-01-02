"""Browser-facing SSE relay for OpenAI Responses API streams."""

from collections.abc import AsyncIterator
import asyncio
import json
import logging
import os
import time
from typing import Any

from fastapi import FastAPI, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent
from openai import AsyncOpenAI
from pydantic import BaseModel, Field

logger = logging.getLogger("llm-sse-relay")
logging.basicConfig(level=logging.INFO)

app = FastAPI()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8_000)
    model: str | None = None


class ClientDisconnected(Exception):
    pass


def log_marker(event: str, **fields: Any) -> None:
    logger.info(json.dumps({"event": event, "ts": time.time(), **fields}, separators=(",", ":")))


def model_dump(value: Any) -> Any:
    if hasattr(value, "model_dump"):
        return value.model_dump(mode="json")
    return value


def event_type(event: Any) -> str:
    return getattr(event, "type", "") or ""


def event_sequence(event: Any, fallback: int) -> str:
    sequence = getattr(event, "sequence_number", None)
    return str(sequence if sequence is not None else fallback)


def error_payload(response: Any) -> dict[str, Any]:
    error = getattr(response, "error", None)
    if error is None:
        return {"code": "response_failed", "message": "The upstream response failed"}
    payload = model_dump(error)
    return {
        "code": payload.get("code") or "response_failed",
        "message": payload.get("message") or "The upstream response failed",
    }


def incomplete_payload(response: Any) -> dict[str, Any]:
    details = getattr(response, "incomplete_details", None)
    reason = getattr(details, "reason", None) if details is not None else None
    return {"reason": reason or "unknown"}


def usage_payload(response: Any) -> dict[str, Any] | None:
    usage = getattr(response, "usage", None)
    if usage is None:
        return None
    return model_dump(usage)


async def openai_response_stream(payload: ChatRequest) -> AsyncIterator[Any]:
    """Create the upstream Responses API stream."""
    client = AsyncOpenAI(base_url=os.getenv("OPENAI_BASE_URL") or None)
    model = payload.model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    return await client.responses.create(
        model=model,
        input=payload.message,
        stream=True,
    )


@app.post("/chat/stream", response_class=EventSourceResponse)
async def chat_stream(payload: ChatRequest, request: Request) -> AsyncIterator[ServerSentEvent]:
    """Relay Responses API events as a stable application-level SSE contract."""
    model = payload.model or os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    upstream = None
    terminal_seen = False
    local_sequence = 0
    log_marker("relay_started", model=model)

    try:
        yield ServerSentEvent(event="started", data={"model": model}, id="0")
        upstream = await openai_response_stream(payload)

        async for provider_event in upstream:
            if await request.is_disconnected():
                raise ClientDisconnected()

            kind = event_type(provider_event)
            sequence = event_sequence(provider_event, local_sequence)
            local_sequence += 1

            if kind == "response.output_text.delta":
                yield ServerSentEvent(
                    event="token",
                    data={"text": provider_event.delta},
                    id=sequence,
                )
            elif kind == "response.completed":
                usage = usage_payload(provider_event.response)
                if usage is not None:
                    yield ServerSentEvent(event="usage", data=usage, id=f"{sequence}-usage")
                yield ServerSentEvent(
                    event="completed",
                    data={"status": "completed"},
                    id=sequence,
                )
                terminal_seen = True
            elif kind == "response.incomplete":
                usage = usage_payload(provider_event.response)
                if usage is not None:
                    yield ServerSentEvent(event="usage", data=usage, id=f"{sequence}-usage")
                yield ServerSentEvent(
                    event="incomplete",
                    data=incomplete_payload(provider_event.response),
                    id=sequence,
                )
                terminal_seen = True
            elif kind == "response.failed":
                yield ServerSentEvent(
                    event="failed",
                    data=error_payload(provider_event.response),
                    id=sequence,
                )
                terminal_seen = True
            elif kind == "error":
                yield ServerSentEvent(
                    event="error",
                    data={"code": "upstream_error", "message": "The upstream stream returned an error"},
                    id=sequence,
                )
                terminal_seen = True

        if not terminal_seen:
            yield ServerSentEvent(
                event="error",
                data={
                    "code": "stream_interrupted",
                    "message": "The upstream stream ended before a terminal event",
                    "retryable": True,
                },
                id=str(local_sequence),
            )

    except ClientDisconnected:
        log_marker("client_disconnected", model=model)
    except asyncio.CancelledError:
        log_marker("relay_cancelled", model=model)
        raise
    except Exception as exc:
        log_marker("relay_error", model=model, error_type=type(exc).__name__)
        yield ServerSentEvent(
            event="error",
            data={
                "code": "relay_error",
                "message": "The relay could not complete the upstream stream",
                "retryable": True,
            },
            id=str(local_sequence + 1),
        )
    finally:
        if upstream is not None:
            close_started = time.perf_counter()
            try:
                await upstream.close()
                close_ms = round((time.perf_counter() - close_started) * 1000, 2)
                log_marker("upstream_closed", model=model, close_ms=close_ms)
            except Exception as exc:
                log_marker("upstream_close_error", model=model, error_type=type(exc).__name__)
        log_marker("relay_finished", model=model)
