"""Broken control: relay that never closes the upstream stream.

This is what most tutorial code actually does: consume the SDK stream in a
generator with no close() in a finally block and no disconnect detection.
When the browser client goes away, the upstream generation keeps running and
billing tokens nobody will ever read. measure_stream.py uses it as the
cancellation control.
"""

import json
import os
from typing import Any

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from openai import AsyncOpenAI

app = FastAPI()


@app.post("/chat/stream")
async def chat_stream_naive(payload: dict[str, Any]):
    async def generate():
        client = AsyncOpenAI(base_url=os.getenv("OPENAI_BASE_URL") or None)
        stream = await client.responses.create(
            model="gpt-4o-mini",
            input=payload.get("message", ""),
            stream=True,
        )
        async for event in stream:
            if getattr(event, "type", "") == "response.output_text.delta":
                yield f"event: token\ndata: {json.dumps({'text': event.delta})}\n\n"
            elif getattr(event, "type", "") == "response.completed":
                yield 'event: completed\ndata: {"status": "completed"}\n\n'

    return StreamingResponse(generate(), media_type="text/event-stream")
