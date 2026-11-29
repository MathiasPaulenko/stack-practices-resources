"""UUID generation examples: v4, v7, ULID fallback, and binary storage.

Companion to https://stackpractices.com/recipes/uuid-generation/
"""
import time
import uuid


def new_v4() -> uuid.UUID:
    """Random UUID — unpredictable, poor index locality."""
    return uuid.uuid4()


def new_v7() -> uuid.UUID:
    """Time-ordered UUID — first 48 bits are a Unix ms timestamp."""
    return uuid.uuid7()


def ulid_from_uuid7(uid: uuid.UUID) -> str:
    """Encode a uuid7's 128-bit value as a 26-char Crockford base32 ULID."""
    alphabet = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
    n = uid.int
    chars = []
    for _ in range(26):
        chars.append(alphabet[n & 31])
        n >>= 5
    return "".join(reversed(chars))


def to_bytes(uid: uuid.UUID) -> bytes:
    """16-byte representation for BINARY(16) storage."""
    return uid.bytes


def from_bytes(data: bytes) -> uuid.UUID:
    return uuid.UUID(bytes=data)


if __name__ == "__main__":
    v4, v7 = new_v4(), new_v7()
    print("v4:", v4)
    print("v7:", v7)
    print("ULID:", ulid_from_uuid7(v7))
    # v7 sorting by generation order
    a, b = new_v7(), new_v7()
    print("v7 time-ordered:", str(a) < str(b))
    time.sleep(0.001)
    print("roundtrip:", from_bytes(to_bytes(v4)) == v4)
