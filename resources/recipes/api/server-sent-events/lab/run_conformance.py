#!/usr/bin/env python3
"""Black-box conformance checks for the SSE contract servers."""

import argparse
import json
import socket
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

CANONICAL = (
    b"id: 1\nretry: 250\ndata: hello\n\n"
    b"id: 2\nevent: notice\ndata: first line\ndata: second line\n\n"
    b": heartbeat\nid: 3\ndata: done\n\n"
)

EDGE = (
    b"foo: ignored\n"
    b"id: 7\n"
    b"data: kept\n\n"
    b"retry: nope\n"
    b"data: retry unchanged\n\n"
    b"id: bad\x00id\n"
    b"data: id ignored\n\n"
    b"data: trailing incomplete"
)

REPLAY_INITIAL = (
    b"id: 1\nretry: 250\ndata: replay one\n\n"
    b"id: 2\ndata: replay two\n\n"
)

REPLAY_MISSED = (
    b"id: 3\ndata: replay three\n\n"
    b"id: 4\ndata: replay four\n\n"
)


class HttpStream:
    def __init__(self, url, extra_headers=None, timeout=4):
        parsed = urlparse(url)
        self.host = parsed.hostname
        self.port = parsed.port or 80
        path = parsed.path or "/"
        if parsed.query:
            path += "?" + parsed.query
        self.started = time.monotonic()
        self.sock = socket.create_connection((self.host, self.port), timeout=timeout)
        self.sock.settimeout(timeout)
        headers = {
            "Host": f"{self.host}:{self.port}",
            "Accept": "text/event-stream",
            "Connection": "close",
        }
        if extra_headers:
            headers.update(extra_headers)
        request = "GET {} HTTP/1.1\r\n{}\r\n".format(
            path,
            "".join(f"{name}: {value}\r\n" for name, value in headers.items()),
        )
        self.sock.sendall(request.encode("ascii"))
        self.buffer = b""
        raw_headers = self._read_until(b"\r\n\r\n")
        header_lines = raw_headers.decode("iso-8859-1").split("\r\n")
        self.status = int(header_lines[0].split()[1])
        self.headers = {}
        for line in header_lines[1:]:
            if ":" in line:
                name, value = line.split(":", 1)
                self.headers[name.strip().lower()] = value.strip()

    def elapsed(self):
        return time.monotonic() - self.started

    def _recv(self):
        data = self.sock.recv(65536)
        if not data:
            raise EOFError("response ended")
        return data

    def _read_exact(self, size):
        while len(self.buffer) < size:
            self.buffer += self._recv()
        data = self.buffer[:size]
        self.buffer = self.buffer[size:]
        return data

    def _read_until(self, marker):
        while marker not in self.buffer:
            self.buffer += self._recv()
        end = self.buffer.index(marker) + len(marker)
        data = self.buffer[:end]
        self.buffer = self.buffer[end:]
        return data

    def chunks(self):
        chunked = self.headers.get("transfer-encoding", "").lower() == "chunked"
        if chunked:
            while True:
                line = self._read_until(b"\r\n")[:-2]
                size = int(line.split(b";", 1)[0], 16)
                if size == 0:
                    self._read_until(b"\r\n")
                    return
                data = self._read_exact(size)
                self._read_exact(2)
                yield data, self.elapsed()
        else:
            remaining = int(self.headers.get("content-length", "0"))
            while remaining:
                data = self._read_exact(remaining)
                yield data, self.elapsed()
                remaining = 0

    def close(self):
        self.sock.close()


def collect(url, headers=None, stop_when=None, timeout=4):
    stream = HttpStream(url, headers, timeout)
    chunks = []
    body = b""
    eof = False
    try:
        for data, arrived in stream.chunks():
            chunks.append({"at_ms": round(arrived * 1000, 2), "bytes": len(data)})
            body += data
            if stop_when and stop_when(body):
                break
        else:
            eof = True
        if not stop_when:
            eof = True
    except (EOFError, socket.timeout):
        eof = True
    finally:
        stream.close()
    return stream.status, stream.headers, body, chunks, eof


def frame_times(body, chunks):
    times = []
    consumed = 0
    for chunk in chunks:
        start = consumed
        consumed += chunk["bytes"]
        raw = body[start:consumed]
        consumed_in_chunk = 0
        while b"\n\n" in raw[consumed_in_chunk:]:
            idx = raw.index(b"\n\n", consumed_in_chunk) + 2
            times.append(chunk["at_ms"])
            consumed_in_chunk = idx
    return times


def case_result(ok, **details):
    return {"pass": bool(ok), **details}


def run_backend(name, base):
    with urllib.request.urlopen(base + "/healthz", timeout=3) as response:
        health = json.loads(response.read().decode())

    cases = {}

    status, headers, body, chunks, eof = collect(base + "/canonical")
    cases["canonical_exact_bytes"] = case_result(
        status == 200 and body == CANONICAL,
        status=status,
        expected_bytes=len(CANONICAL),
        observed_bytes=len(body),
        eof=eof,
    )
    times = frame_times(body, chunks)
    first = times[0] if times else None
    final = times[-1] if times else None
    span = round(final - first, 2) if first is not None and final is not None else 0
    cases["canonical_incremental_flush"] = case_result(
        first is not None and first < 200 and span > 300,
        first_frame_ms=first,
        final_frame_ms=final,
        span_ms=span,
        chunks=chunks,
    )
    content_type = headers.get("content-type", "")
    cases["sse_headers"] = case_result(
        content_type.startswith("text/event-stream") and headers.get("connection", "").lower() != "keep-alive",
        content_type=content_type,
        connection=headers.get("connection"),
        cache_control=headers.get("cache-control"),
        x_accel_buffering=headers.get("x-accel-buffering"),
    )

    status, headers, body, chunks, eof = collect(base + "/edge")
    cases["edge_exact_bytes"] = case_result(
        status == 200 and body == EDGE and eof,
        status=status,
        expected_bytes=len(EDGE),
        observed_bytes=len(body),
        eof=eof,
    )

    status, headers, body, chunks, eof = collect(base + "/replay")
    cases["replay_initial_close"] = case_result(
        status == 200 and body == REPLAY_INITIAL and eof,
        status=status,
        expected_bytes=len(REPLAY_INITIAL),
        observed_bytes=len(body),
        eof=eof,
    )

    status, headers, body, chunks, eof = collect(
        base + "/replay",
        headers={"Last-Event-ID": "2"},
        stop_when=lambda data: REPLAY_MISSED in data,
        timeout=3,
    )
    cases["replay_missed_events"] = case_result(
        status == 200 and REPLAY_MISSED in body,
        status=status,
        observed_bytes=len(body),
        first_chunk_ms=chunks[0]["at_ms"] if chunks else None,
    )

    passed = sum(1 for result in cases.values() if result["pass"])
    return {
        "runtime": health.get("runtime"),
        "framework": health.get("framework"),
        "passed": passed,
        "total": len(cases),
        "cases": cases,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", action="append", required=True, help="name=http://host:port")
    parser.add_argument("--out", default="results/conformance-matrix.json")
    args = parser.parse_args()

    backends = {}
    for item in args.backend:
        name, base = item.split("=", 1)
        backends[name] = run_backend(name, base.rstrip("/"))

    result = {
        "label": "sse-cross-backend-conformance",
        "measured_on": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runner": "lab/run_conformance.py",
        "backends": backends,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({name: f"{data['passed']}/{data['total']}" for name, data in backends.items()}, indent=2))
    print("wrote", out)

    if any(data["passed"] != data["total"] for data in backends.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
