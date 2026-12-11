import platform
import time

from flask import Response, request, send_file

from canonical import app

EDGE_BYTES = (
    b"foo: ignored\n"
    b"id: 7\n"
    b"data: kept\n\n"
    b"retry: nope\n"
    b"data: retry unchanged\n\n"
    b"id: bad\x00id\n"
    b"data: id ignored\n\n"
    b"data: trailing incomplete"
)

REPLAY_EVENTS = {
    1: "id: 1\nretry: 250\ndata: replay one\n\n",
    2: "id: 2\ndata: replay two\n\n",
    3: "id: 3\ndata: replay three\n\n",
    4: "id: 4\ndata: replay four\n\n",
}
REPLAY_REQUESTS = []


def sse_response(body):
    return Response(
        body,
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/")
def client():
    return send_file("client.html")


@app.get("/healthz")
def healthz():
    return {
        "backend": "python",
        "runtime": f"Python {platform.python_version()}",
        "framework": "Flask",
    }


@app.get("/debug/replay-requests")
def replay_requests():
    return REPLAY_REQUESTS[-20:]


@app.get("/edge")
def edge():
    return sse_response(EDGE_BYTES)


@app.get("/replay")
def replay():
    last_event_id = request.headers.get("Last-Event-ID")
    REPLAY_REQUESTS.append({"lastEventId": last_event_id})

    if last_event_id is None:
        def initial():
            yield REPLAY_EVENTS[1].encode()
            yield REPLAY_EVENTS[2].encode()

        return sse_response(initial())

    if not last_event_id.isdigit() or int(last_event_id) > 4:
        reset = "event: reset\ndata: outside replay window\n\n".encode()
        return sse_response([reset])

    last_id = int(last_event_id)

    def resumed():
        for event_id, frame in REPLAY_EVENTS.items():
            if event_id > last_id:
                yield frame.encode()
        while True:
            yield b": heartbeat\n\n"
            time.sleep(15)

    return sse_response(resumed())


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, threaded=True)
