"""Small threaded HTTP target that exposes per-connection evidence."""
import argparse
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse


class Stats:
    def __init__(self):
        self.lock = threading.Lock()
        self.total_connections = 0
        self.active_connections = 0
        self.total_requests = 0
        self.active_requests = 0
        self.next_connection_id = 0

    def connection_opened(self):
        with self.lock:
            self.next_connection_id += 1
            self.total_connections += 1
            self.active_connections += 1
            return self.next_connection_id

    def connection_closed(self):
        with self.lock:
            self.active_connections -= 1

    def request_started(self):
        with self.lock:
            self.total_requests += 1
            self.active_requests += 1

    def request_finished(self):
        with self.lock:
            self.active_requests -= 1

    def snapshot(self):
        with self.lock:
            return {
                "total_connections": self.total_connections,
                "active_connections": self.active_connections,
                "total_requests": self.total_requests,
                "active_requests": self.active_requests,
            }


class PoolTargetHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def setup(self):
        super().setup()
        self.connection_id = self.server.stats.connection_opened()

    def finish(self):
        try:
            self.server.stats.connection_closed()
        finally:
            super().finish()

    def log_message(self, format, *args):
        return

    def _send_json(self, payload, status=200):
        body = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        reason = "OK" if status == 200 else "ERROR"
        headers = (
            f"HTTP/1.1 {status} {reason}\r\n"
            "Content-Type: application/json\r\n"
            f"Content-Length: {len(body)}\r\n"
            "Connection: keep-alive\r\n"
            "Keep-Alive: timeout=5\r\n"
            "\r\n"
        ).encode("ascii")
        self.wfile.write(headers + body)

    def do_GET(self):
        self.server.stats.request_started()
        try:
            parsed = urlparse(self.path)
            if parsed.path == "/stats":
                payload = self.server.stats.snapshot()
            else:
                sleep_ms = 0
                if parsed.path == "/slow":
                    sleep_ms = int(parse_qs(parsed.query).get("ms", ["500"])[0])
                    time.sleep(sleep_ms / 1000)
                payload = {
                    "ok": True,
                    "connection_id": self.connection_id,
                    "sleep_ms": sleep_ms,
                }
            self._send_json(payload)
        finally:
            self.server.stats.request_finished()


class PoolTargetServer(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, address):
        self.stats = Stats()
        super().__init__(address, PoolTargetHandler)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    server = PoolTargetServer(("0.0.0.0", args.port))
    print(f"pool target listening on {args.port}", flush=True)
    server.serve_forever()
