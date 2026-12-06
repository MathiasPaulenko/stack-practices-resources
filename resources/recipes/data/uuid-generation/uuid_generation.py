"""UUID generation examples: v4, v7, ULID, validation, and binary storage.

Companion to https://stackpractices.com/recipes/uuid-generation/
Requires Python 3.9+. On Python 3.14+ new_v7() uses the standard library;
older versions use the RFC 9562-compatible fallback in uuid7_fallback().
"""

from __future__ import annotations

import secrets
import time
import uuid

ULID_ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"


def new_v4() -> uuid.UUID:
    """Return a random UUIDv4."""
    return uuid.uuid4()


def uuid7_fallback(timestamp_ms: int | None = None) -> uuid.UUID:
    """Build an RFC 9562 UUIDv7 for Python versions without uuid.uuid7().

    This fallback is unique and correctly laid out, but it does not coordinate
    monotonicity between callers in the same millisecond.
    """
    if timestamp_ms is None:
        timestamp_ms = time.time_ns() // 1_000_000
    if not 0 <= timestamp_ms < 1 << 48:
        raise ValueError("timestamp_ms must fit in 48 bits")

    rand_a = secrets.randbits(12)
    rand_b = secrets.randbits(62)
    value = (
        (timestamp_ms << 80)
        | (0x7 << 76)
        | (rand_a << 64)
        | (0b10 << 62)
        | rand_b
    )
    return uuid.UUID(int=value)


def new_v7() -> uuid.UUID:
    """Return a time-ordered UUIDv7."""
    if hasattr(uuid, "uuid7"):
        return uuid.uuid7()
    return uuid7_fallback()


def uuid7_timestamp_ms(uid: uuid.UUID) -> int:
    """Extract the Unix epoch milliseconds stored in a UUIDv7."""
    if uid.version != 7:
        raise ValueError("expected a UUIDv7")
    return uid.int >> 80


def new_ulid(timestamp_ms: int | None = None) -> str:
    """Return a canonical 26-character ULID string."""
    if timestamp_ms is None:
        timestamp_ms = time.time_ns() // 1_000_000
    if not 0 <= timestamp_ms < 1 << 48:
        raise ValueError("timestamp_ms must fit in 48 bits")
    value = (timestamp_ms << 80) | secrets.randbits(80)
    return "".join(ULID_ALPHABET[(value >> shift) & 31] for shift in range(125, -1, -5))


def ulid_timestamp_ms(value: str) -> int:
    """Extract the timestamp from a canonical ULID string."""
    if len(value) != 26:
        raise ValueError("ULID must contain 26 characters")
    number = 0
    for char in value.upper():
        number = (number << 5) | ULID_ALPHABET.index(char)
    return number >> 80


def parse_external_uuid(value: str) -> uuid.UUID | None:
    """Parse user-controlled input without letting UUID errors escape."""
    try:
        return uuid.UUID(value)
    except (AttributeError, TypeError, ValueError):
        return None


def to_bytes(uid: uuid.UUID) -> bytes:
    """Return the 16-byte big-endian representation used by binary columns."""
    return uid.bytes


def from_bytes(data: bytes) -> uuid.UUID:
    return uuid.UUID(bytes=data)


if __name__ == "__main__":
    v4, v7 = new_v4(), new_v7()
    print("v4:", v4)
    print("v7:", v7)
    print("v7 timestamp ms:", uuid7_timestamp_ms(v7))
    print("ULID:", new_ulid())
    print("roundtrip:", from_bytes(to_bytes(v4)) == v4)
