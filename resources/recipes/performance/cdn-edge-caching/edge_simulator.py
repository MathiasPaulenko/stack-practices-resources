"""Run a local two-server edge-cache probe and write a request transcript."""

from __future__ import annotations

import http.client
import re
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "outputs"

ASSETS = {
    "/assets/app.v1.js": b'console.log("asset-v1");\n',
    "/assets/app.v2.js": b'console.log("asset-v2");\n',
}


class OriginHandler(BaseHTTPRequestHandler):
    server_version = "ToyOrigin/1.0"

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        body = ASSETS.get(path)
        self.server.origin_fetches.append(path)
        if body is None:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/javascript")
        self.send_header("Cache-Control", "public, max-age=60")
        self.send_header("ETag", f'"{path.rsplit("/", 1)[-1]}"')
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args: object) -> None:
        pass


class EdgeHandler(BaseHTTPRequestHandler):
    server_version = "ToyEdge/1.0"

    def do_GET(self) -> None:
        state = self.server.state
        state["clock"] += 1
        parsed = urlsplit(self.path)
        path = parsed.path
        cookie = self.headers.get("Cookie", "")
        authenticated = bool(self.headers.get("Authorization")) or re.search(r"(?:^|;\s*)(?:session|auth)=", cookie) is not None
        key = path
        entry = state["cache"].get(key)
        outcome = "BYPASS" if authenticated else "MISS"
        age = 0

        if not authenticated and entry and state["clock"] - entry["stored_at"] < entry["ttl"]:
            status, headers, body = entry["status"], entry["headers"], entry["body"]
            outcome = "HIT"
            age = state["clock"] - entry["stored_at"]
        else:
            status, headers, body = self.fetch_from_origin(path)
            if not authenticated and status == 200:
                cache_control = headers.get("cache-control", "")
                match = re.search(r"max-age=(\d+)", cache_control)
                if "public" in cache_control and match:
                    state["cache"][key] = {
                        "status": status,
                        "headers": headers,
                        "body": body,
                        "stored_at": state["clock"],
                        "ttl": int(match.group(1)),
                    }

        self.send_response(status)
        for name, value in headers.items():
            if name.lower() in {"content-type", "cache-control", "etag"}:
                self.send_header(name, value)
        self.send_header("X-Cache", outcome)
        self.send_header("Age", str(age))
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def fetch_from_origin(self, path: str) -> tuple[int, dict[str, str], bytes]:
        connection = http.client.HTTPConnection("127.0.0.1", self.server.origin_port, timeout=5)
        connection.request("GET", path)
        response = connection.getresponse()
        body = response.read()
        headers = {name.lower(): value for name, value in response.getheaders()}
        status = response.status
        connection.close()
        return status, headers, body

    def log_message(self, format: str, *args: object) -> None:
        pass


def start_servers() -> tuple[ThreadingHTTPServer, ThreadingHTTPServer]:
    origin = ThreadingHTTPServer(("127.0.0.1", 0), OriginHandler)
    origin.origin_fetches = []
    edge = ThreadingHTTPServer(("127.0.0.1", 0), EdgeHandler)
    edge.origin_port = origin.server_port
    edge.state = {"clock": 0, "cache": {}}
    threading.Thread(target=lambda: origin.serve_forever(poll_interval=0.05), daemon=True).start()
    threading.Thread(target=lambda: edge.serve_forever(poll_interval=0.05), daemon=True).start()
    return origin, edge


def probe_request(port: int, path: str, headers: dict[str, str] | None = None) -> list[str]:
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    connection.request("GET", path, headers=headers or {})
    response = connection.getresponse()
    body = response.read()
    lines = [
        f"> GET {path}" + (f" cookie={headers['Cookie']}" if headers and "Cookie" in headers else ""),
        f"< {response.status} {response.reason}",
        f"< x-cache: {response.getheader('X-Cache')}",
        f"< age: {response.getheader('Age')}",
        f"< body-bytes: {len(body)}",
        "",
    ]
    connection.close()
    return lines


def run_probe() -> tuple[str, list[str]]:
    origin, edge = start_servers()
    try:
        port = edge.server_port
        requests = [
            ("/assets/app.v1.js", None),
            ("/assets/app.v1.js", None),
            ("/assets/app.v1.js?utm_source=newsletter&utm_medium=email", None),
            ("/assets/app.v1.js?utm_medium=email&utm_source=newsletter", None),
            ("/assets/app.v1.js", {"Cookie": "session=abc123"}),
            ("/assets/app.v2.js", None),
            ("/assets/app.v2.js", None),
        ]
        lines: list[str] = []
        for path, headers in requests:
            lines.extend(probe_request(port, path, headers))
        lines.extend(
            [
                f"# origin-fetches: {len(origin.origin_fetches)}",
                f"# origin-paths: {', '.join(origin.origin_fetches)}",
                "# toy-edge-key: path only; query strings are safe to ignore here because filenames carry immutable versions",
            ]
        )
        return "\n".join(lines) + "\n", origin.origin_fetches
    finally:
        edge.shutdown()
        origin.shutdown()
        edge.server_close()
        origin.server_close()


def main() -> int:
    transcript, _ = run_probe()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUTPUT_DIR / "probe-transcript.txt").write_text(transcript, encoding="utf-8")
    print(transcript, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
