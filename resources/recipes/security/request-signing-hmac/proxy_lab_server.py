"""Minimal HMAC-verifying HTTP server used by the mitmproxy mutation lab."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import urlsplit

from hmac_core import canonical_query, verify

SECRET = "correct-horse-test-key"
FIXED_NOW = datetime(2025, 1, 2, 3, 4, 6, tzinfo=timezone.utc)


class Handler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length)
        split = urlsplit(self.path)
        signature = self.headers.get("X-Request-Signature", "")
        timestamp = self.headers.get("X-Request-Timestamp", "")
        try:
            canonical = canonical_query(split.query)
        except ValueError:
            canonical = "<invalid>"
        ok = verify(
            SECRET,
            "POST",
            split.path,
            split.query,
            timestamp,
            body,
            signature,
            now=FIXED_NOW,
        )
        payload = {
            "verified": ok,
            "receivedPath": self.path,
            "canonicalQuery": canonical,
            "bodySha256": hashlib.sha256(body).hexdigest(),
        }
        data = json.dumps(payload, sort_keys=True).encode("utf-8")
        self.send_response(200 if ok else 401)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format: str, *args) -> None:
        return


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18181)
    args = parser.parse_args()
    HTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
