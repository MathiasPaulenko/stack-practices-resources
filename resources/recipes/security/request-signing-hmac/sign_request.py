#!/usr/bin/env python3
"""CLI and conformance runner for the canonical HMAC signing core."""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

from hmac_core import canonical_string, headers_for, sign, verify, _parse_timestamp


def _read_cases(path: Path) -> list[dict[str, object]]:
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        ident, secret64, method, path64, query64, timestamp, body64, canonical64, signature = line.split("\t")
        cases.append(
            {
                "id": ident,
                "secret": base64.b64decode(secret64).decode("utf-8"),
                "method": method,
                "path": base64.b64decode(path64).decode("utf-8"),
                "query": base64.b64decode(query64).decode("utf-8"),
                "timestamp": timestamp,
                "body": base64.b64decode(body64),
                "canonical": base64.b64decode(canonical64).decode("utf-8"),
                "signature": signature,
            }
        )
    return cases


def conformance(path: str) -> None:
    rows = []
    for case in _read_cases(Path(path)):
        got_canonical = canonical_string(case["method"], case["path"], case["query"], case["timestamp"], case["body"])
        got_signature = sign(case["secret"], case["method"], case["path"], case["query"], case["timestamp"], case["body"])
        now = _parse_timestamp(case["timestamp"])
        rows.append(
            {
                "id": case["id"],
                "canonical": got_canonical,
                "canonicalMatches": got_canonical == case["canonical"],
                "signature": got_signature,
                "signatureMatches": got_signature == case["signature"],
                "verify": verify(case["secret"], case["method"], case["path"], case["query"], case["timestamp"], case["body"], case["signature"], now=now),
            }
        )
    print(json.dumps(rows, ensure_ascii=False, sort_keys=True))


def _read_edge_cases(path: Path) -> list[dict[str, object]]:
    cases = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        ident, secret64, method, path64, query64, timestamp, now, body64, signature, expected = line.split("\t")
        cases.append(
            {
                "id": ident,
                "secret": base64.b64decode(secret64).decode("utf-8"),
                "method": method,
                "path": base64.b64decode(path64).decode("utf-8"),
                "query": base64.b64decode(query64).decode("utf-8"),
                "timestamp": timestamp,
                "now": now,
                "body": base64.b64decode(body64),
                "signature": signature,
                "expected": expected == "true",
            }
        )
    return cases


def edge_cases(path: str) -> None:
    rows = []
    for case in _read_edge_cases(Path(path)):
        actual = False
        threw = False
        try:
            now = _parse_timestamp(case["now"])
            actual = verify(
                case["secret"], case["method"], case["path"], case["query"], case["timestamp"],
                case["body"], case["signature"], now=now,
            )
        except Exception:
            threw = True
        rows.append(
            {
                "id": case["id"],
                "expected": case["expected"],
                "actual": actual,
                "threw": threw,
                "pass": not threw and actual == case["expected"],
            }
        )
    print(json.dumps(rows, ensure_ascii=False, sort_keys=True))


def main() -> None:
    if len(sys.argv) == 3 and sys.argv[1] == "--conformance":
        conformance(sys.argv[2])
        return
    if len(sys.argv) == 3 and sys.argv[1] == "--edge-cases":
        edge_cases(sys.argv[2])
        return
    body = b'{"item":"book","qty":1}'
    headers = headers_for(
        "test-secret", "POST", "/api/orders", "b=two%20words&a=1&a=2", body,
        timestamp="2025-01-02T03:04:05Z",
    )
    print(headers)
    print(
        verify(
            "test-secret", "POST", "/api/orders", "a=2&a=1&b=two%20words",
            headers["X-Request-Timestamp"], body, headers["X-Request-Signature"],
            now=_parse_timestamp(headers["X-Request-Timestamp"]),
        )
    )


if __name__ == "__main__":
    main()
