"""FastAPI implementation of the multi-instance notification lab."""

import asyncio
import json
import os
import re
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import redis.asyncio as redis
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse

from contract import LocalDelivery, replay_plan

PORT = int(os.getenv("PORT", "8000"))
REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379")
INSTANCE = os.getenv("INSTANCE", f"python-{os.getpid()}")
REPLAY = os.getenv("REPLAY", "true") != "false"
CHANNEL = "notifications"
RETAINED_MESSAGES = int(os.getenv("RETAINED_MESSAGES", "20"))
TARGET_RE = re.compile(r"^(room|user|ephemeral):[A-Za-z0-9_.-]{1,80}$")

registry = LocalDelivery()
redis_client: redis.Redis | None = None
pubsub_task: asyncio.Task[None] | None = None
client_html = Path(__file__).with_name("client.html").read_text(encoding="utf-8")
client_core = Path(__file__).with_name("client-core.mjs").read_text(encoding="utf-8")


def stream_key(target: str) -> str:
    return f"notifications:{target}"


async def send_socket(socket: WebSocket, encoded: str) -> None:
    await socket.send_text(encoded)


async def listen_for_notifications() -> None:
    assert redis_client is not None
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(CHANNEL)
    try:
        async for item in pubsub.listen():
            if item.get("type") != "message":
                continue
            encoded = item["data"]
            try:
                message = json.loads(encoded)
                await registry.deliver(message["target"], encoded, send_socket)
            except (KeyError, json.JSONDecodeError):
                continue
    finally:
        await pubsub.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global redis_client, pubsub_task
    redis_client = redis.from_url(REDIS_URL, decode_responses=True)
    pubsub_task = asyncio.create_task(listen_for_notifications())
    yield
    if pubsub_task:
        pubsub_task.cancel()
    if redis_client:
        await redis_client.aclose()


app = FastAPI(lifespan=lifespan)


@app.get("/health")
async def health() -> JSONResponse:
    assert redis_client is not None
    try:
        await redis_client.ping()
    except Exception:
        return JSONResponse(
            {"ok": False, "instance": INSTANCE, "replay": REPLAY, "error": "redis unavailable"},
            status_code=503,
        )
    return JSONResponse({"ok": True, "instance": INSTANCE, "replay": REPLAY})


@app.get("/", response_class=HTMLResponse)
async def index() -> str:
    return client_html


@app.get("/client-core.mjs")
async def client_core_module() -> HTMLResponse:
    return HTMLResponse(client_core, media_type="text/javascript")


@app.post("/notify", status_code=202)
async def notify(request: Request) -> JSONResponse:
    assert redis_client is not None
    try:
        data = await request.json()
    except json.JSONDecodeError:
        return JSONResponse({"error": "invalid JSON"}, status_code=400)

    target = data.get("target", "")
    text = str(data.get("text", ""))[:1000]
    kind = str(data.get("type", "info"))[:40]
    if not TARGET_RE.fullmatch(target) or not text:
        return JSONResponse({"error": "target and non-empty text are required"}, status_code=400)

    durable = REPLAY and not target.startswith("ephemeral:")
    message = {
        "type": "notification",
        "id": None if durable else f"live-{INSTANCE}-{uuid.uuid4()}",
        "target": target,
        "kind": kind,
        "text": text,
        "ts": int(time.time() * 1000),
        "instance": INSTANCE,
    }

    if durable:
        message["id"] = await redis_client.xadd(
            stream_key(target),
            {
                "target": target,
                "kind": kind,
                "text": text,
                "ts": str(message["ts"]),
                "instance": INSTANCE,
            },
            maxlen=RETAINED_MESSAGES,
            approximate=False,
        )

    encoded = json.dumps(message, separators=(",", ":"))
    await redis_client.publish(CHANNEL, encoded)
    return JSONResponse(message, status_code=202)


async def read_stream_entries(target: str) -> list[dict[str, Any]]:
    assert redis_client is not None
    rows = await redis_client.xrange(stream_key(target), "-", "+")
    entries = []
    for entry_id, fields in rows:
        entries.append(
            {
                "type": "notification",
                "id": entry_id,
                "target": fields.get("target"),
                "kind": fields.get("kind"),
                "text": fields.get("text"),
                "ts": int(fields.get("ts", "0")),
                "instance": fields.get("instance"),
            }
        )
    return entries


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    target = websocket.query_params.get("target", "room:orders")
    user = websocket.query_params.get("user", "anonymous")
    last_seen = websocket.query_params.get("lastSeen")

    if not TARGET_RE.fullmatch(target) or (
        target.startswith("user:") and target != f"user:{user}"
    ):
        await websocket.close(code=4403, reason="target not allowed for this user")
        return

    registry.join(target, websocket)
    await websocket.send_text(
        json.dumps({"type": "connected", "instance": INSTANCE, "target": target})
    )

    try:
        if REPLAY and last_seen and not target.startswith("ephemeral:"):
            entries = await read_stream_entries(target)
            plan = replay_plan(entries, last_seen)
            if plan["status"] == "gap":
                await websocket.send_text(
                    json.dumps({"type": "gap", "reason": plan["reason"], "target": target})
                )
            else:
                for entry in plan["entries"]:
                    await websocket.send_text(json.dumps(entry, separators=(",", ":")))

        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        registry.leave(target, websocket)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=PORT)
