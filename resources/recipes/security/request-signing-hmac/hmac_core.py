"""Canonical HMAC-SHA256 request signing core.

The contract is deliberately byte-oriented: method, path, canonical query,
timestamp and SHA-256 hex digest of the raw body, joined by LF.
"""

from __future__ import annotations

import hashlib
import hmac
import re
from datetime import datetime, timezone

UNRESERVED = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"
)


def uri_encode(text: str) -> str:
    out = []
    for byte in text.encode("utf-8"):
        char = chr(byte)
        if char in UNRESERVED:
            out.append(char)
        else:
            out.append(f"%{byte:02X}")
    return "".join(out)


def uri_decode(text: str) -> str:
    raw = bytearray()
    i = 0
    while i < len(text):
        if text[i] == "%":
            if i + 2 >= len(text):
                raise ValueError("truncated percent escape")
            raw.append(int(text[i + 1 : i + 3], 16))
            i += 3
        else:
            raw.extend(text[i].encode("utf-8"))
            i += 1
    return raw.decode("utf-8")


def canonical_query(query: str) -> str:
    if not query:
        return ""
    pairs = []
    for part in query.split("&"):
        key, separator, value = part.partition("=")
        if not separator:
            value = ""
        pairs.append((uri_encode(uri_decode(key)), uri_encode(uri_decode(value))))
    pairs.sort(key=lambda pair: (pair[0], pair[1]))
    return "&".join(f"{key}={value}" for key, value in pairs)


def canonical_string(method: str, path: str, query: str, timestamp: str, body: bytes) -> str:
    body_sha256 = hashlib.sha256(body).hexdigest()
    return "\n".join(
        [method.upper(), path, canonical_query(query), timestamp, body_sha256]
    )


def sign(secret: str, method: str, path: str, query: str, timestamp: str, body: bytes) -> str:
    message = canonical_string(method, path, query, timestamp, body).encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()


def _parse_timestamp(timestamp: str) -> datetime:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", timestamp):
        raise ValueError("timestamp must use RFC 3339 UTC whole seconds")
    parsed = datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%SZ")
    return parsed.replace(tzinfo=timezone.utc)


def verify(
    secret: str,
    method: str,
    path: str,
    query: str,
    timestamp: str,
    body: bytes,
    signature: str,
    now: datetime | None = None,
    max_age_seconds: int = 300,
) -> bool:
    try:
        sent_at = _parse_timestamp(timestamp)
    except ValueError:
        return False
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None:
        current = current.replace(tzinfo=timezone.utc)
    if abs((current - sent_at).total_seconds()) > max_age_seconds:
        return False
    if not isinstance(signature, str):
        return False
    try:
        expected = sign(secret, method, path, query, timestamp, body)
    except ValueError:
        return False
    if len(expected) != len(signature):
        return False
    return hmac.compare_digest(expected.encode("ascii"), signature.lower().encode("utf-8"))


def headers_for(secret: str, method: str, path: str, query: str, body: bytes, timestamp: str | None = None) -> dict[str, str]:
    stamp = timestamp or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "X-Request-Timestamp": stamp,
        "X-Request-Signature": sign(secret, method, path, query, stamp, body),
    }
