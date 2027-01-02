"""Static server + same-origin proxy for the browser demo.

Serves demo.html / stream-chat.js / sse-parser.js and forwards /chat/stream
to the relay so the demo page and the SSE endpoint share an origin — the
topology a production deployment would have anyway, and no CORS noise.

Usage: start the relay and fake upstream first (demo_capture.py does this),
then run this on port 8795.
"""

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, StreamingResponse

app = FastAPI()

RELAY_URL = "http://127.0.0.1:8788/chat/stream"


@app.get("/chat/stream")
async def proxy_get():
    return FileResponse("demo.html")  # GET just shows the page; POST is the stream


@app.post("/chat/stream")
async def proxy_stream(request: Request):
    body = await request.body()
    client = httpx.AsyncClient(timeout=None)
    upstream = await client.send(
        httpx.Request("POST", RELAY_URL, content=body, headers={"content-type": "application/json"}),
        stream=True,
    )

    async def relay_bytes():
        try:
            async for chunk in upstream.aiter_bytes():
                yield chunk
        finally:
            await upstream.aclose()
            await client.aclose()

    return StreamingResponse(
        relay_bytes(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/{path:path}")
async def static_files(path: str):
    if not path:
        path = "demo.html"
    if path not in ("demo.html", "stream-chat.js", "sse-parser.js"):
        return FileResponse("demo.html")
    return FileResponse(path)
