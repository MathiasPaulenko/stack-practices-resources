import json
import os
import random
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

VERSION = os.environ.get("APP_VERSION", "v1")
PORT = int(os.environ.get("PORT", "8080"))
FAIL_RATE = float(os.environ.get("FAIL_RATE", "0"))
FAIL_EVERY = int(os.environ.get("FAIL_EVERY", "0"))

_lock = threading.Lock()
_counts = {}


def record(status: int) -> None:
    key = (VERSION, str(status))
    with _lock:
        _counts[key] = _counts.get(key, 0) + 1


def snapshot():
    with _lock:
        return dict(_counts)


class Handler(BaseHTTPRequestHandler):
    server_version = "DeploymentLab/1.0"

    def log_message(self, fmt, *args):
        return

    def _send(self, status: int, body: bytes, content_type: str = "application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Demo-Version", VERSION)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/health":
            self._send(200, b'{"ok":true}')
            return
        if path == "/metrics":
            lines = [
                "# HELP demo_http_requests_total Requests served by the demo app.",
                "# TYPE demo_http_requests_total counter",
            ]
            for (version, status), count in sorted(snapshot().items()):
                lines.append(
                    f'demo_http_requests_total{{version="{version}",status="{status}"}} {count}'
                )
            body = ("\n".join(lines) + "\n").encode()
            self._send(200, body, "text/plain; version=0.0.4")
            return
        if path != "/":
            self._send(404, b'{"error":"not found"}')
            return

        current = sum(count for (version, _), count in snapshot().items() if version == VERSION) + 1
        fail = random.random() < FAIL_RATE
        if FAIL_EVERY > 0:
            fail = current % FAIL_EVERY == 0
        status = 500 if fail else 200
        record(status)
        payload = json.dumps({"version": VERSION, "status": status}).encode()
        self._send(status, payload)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"deployment lab app {VERSION} listening on {PORT}", flush=True)
    server.serve_forever()
