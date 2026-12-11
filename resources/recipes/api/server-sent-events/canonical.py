import time

from flask import Flask, Response

app = Flask(__name__)

FIRST = "id: 1\nretry: 250\ndata: hello\n\n"
SECOND = "id: 2\nevent: notice\ndata: first line\ndata: second line\n\n"
THIRD = ": heartbeat\nid: 3\ndata: done\n\n"


@app.get("/canonical")
def canonical():
    def generate():
        yield FIRST.encode()
        time.sleep(0.25)
        yield SECOND.encode()
        time.sleep(0.25)
        yield THIRD.encode()

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, threaded=True)
