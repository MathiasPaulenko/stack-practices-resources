"""Broken-control server: the classic manual StreamingResponse SSE relay.

This file exists only as a lab control. It reproduces the implementation that
most tutorials publish: hand-rolled SSE over StreamingResponse, without the
X-Accel-Buffering header. measure_stream.py uses it to show what happens to
that variant behind a buffering reverse proxy. It is not the recipe artifact.
"""

import json
import os
from typing import Any

from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from openai import AsyncOpenAI

app = FastAPI()


@app.post("/chat/stream")
async def chat_stream_manual(payload: dict[str, Any]):
    async def generate():
        client = AsyncOpenAI(base_url=os.getenv("OPENAI_BASE_URL") or None)
        stream = await client.responses.create(
            model="gpt-4o-mini",
            input=payload.get("message", ""),
            stream=True,
        )
        try:
            yield f"event: started\ndata: {json.dumps({'model': 'gpt-4o-mini'})}\n\n"
            async for event in stream:
                if getattr(event, "type", "") == "response.output_text.delta":
                    yield f"event: token\ndata: {json.dumps({'text': event.delta})}\n\n"
                elif getattr(event, "type", "") == "response.completed":
                    yield 'event: completed\ndata: {"status": "completed"}\n\n'
        finally:
            await stream.close()

    return StreamingResponse(generate(), media_type="text/event-stream")
