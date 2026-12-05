"""Production-shaped keyset pagination for PostgreSQL.

The cursor is signed, versioned, and bound to the filter set that produced it.
It uses asyncpg; the synchronous benchmark and correctness scripts use psycopg
so each dependency stays obvious.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Generic, TypeVar
from uuid import UUID

import asyncpg

T = TypeVar("T")
CURSOR_VERSION = 1
SORT_ID = "created_at_desc_id_desc"


class InvalidCursor(ValueError):
    pass


@dataclass
class PageResult(Generic[T]):
    data: list[T]
    next_cursor: str | None
    prev_cursor: str | None
    has_next: bool
    has_previous: bool


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def _b64decode(value: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))
    except Exception as exc:
        raise InvalidCursor("cursor is not valid base64url") from exc


def canonical_filters(filters: dict[str, Any]) -> str:
    return json.dumps(filters, sort_keys=True, separators=(",", ":"))


def filters_digest(filters: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_filters(filters).encode()).hexdigest()[:16]


def encode_cursor(
    created_at: datetime,
    row_id: UUID | str,
    filters: dict[str, Any],
    secret: str,
    ttl_seconds: int = 3600,
) -> str:
    payload = {
        "v": CURSOR_VERSION,
        "sort": SORT_ID,
        "values": [created_at.isoformat(), str(row_id)],
        "filters": filters_digest(filters),
        "exp": int(time.time()) + ttl_seconds,
    }
    body = _b64encode(json.dumps(payload, separators=(",", ":")).encode())
    signature = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{body}.{signature}"


def decode_cursor(
    cursor: str,
    filters: dict[str, Any],
    secret: str,
) -> tuple[datetime, str]:
    try:
        body, signature = cursor.split(".", 1)
    except ValueError as exc:
        raise InvalidCursor("cursor must contain payload and signature") from exc

    expected = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(signature, expected):
        raise InvalidCursor("cursor signature mismatch")

    try:
        payload = json.loads(_b64decode(body))
    except Exception as exc:
        raise InvalidCursor("cursor payload is not valid JSON") from exc

    if payload.get("v") != CURSOR_VERSION or payload.get("sort") != SORT_ID:
        raise InvalidCursor("unsupported cursor version or sort")
    if payload.get("filters") != filters_digest(filters):
        raise InvalidCursor("cursor does not match the requested filters")
    if int(payload.get("exp", 0)) < int(time.time()):
        raise InvalidCursor("cursor expired")

    values = payload.get("values")
    if not isinstance(values, list) or len(values) != 2:
        raise InvalidCursor("cursor values are malformed")

    try:
        created_at = datetime.fromisoformat(values[0])
        row_id = str(UUID(values[1]))
    except Exception as exc:
        raise InvalidCursor("cursor value types are malformed") from exc
    return created_at, row_id


class PostRepository:
    def __init__(self, pool: asyncpg.Pool, cursor_secret: str) -> None:
        self._pool = pool
        self._cursor_secret = cursor_secret

    async def find_page(
        self,
        limit: int = 20,
        after_cursor: str | None = None,
        before_cursor: str | None = None,
        filters: dict[str, Any] | None = None,
    ) -> PageResult[dict[str, Any]]:
        if limit < 1 or limit > 100:
            raise ValueError("limit must be between 1 and 100")
        if after_cursor and before_cursor:
            raise ValueError("use either after_cursor or before_cursor, not both")

        filters = filters or {"status": "published", "deleted": False}
        status = filters["status"]

        async with self._pool.acquire() as conn:
            if after_cursor:
                created_at, row_id = decode_cursor(after_cursor, filters, self._cursor_secret)
                rows = await conn.fetch(
                    """
                    SELECT id, created_at, title, score, status
                    FROM posts
                    WHERE status = $1
                      AND deleted_at IS NULL
                      AND (created_at, id) < ($2, $3::uuid)
                    ORDER BY created_at DESC, id DESC
                    LIMIT $4
                    """,
                    status,
                    created_at,
                    row_id,
                    limit + 1,
                )
                came_backward = False
            elif before_cursor:
                created_at, row_id = decode_cursor(before_cursor, filters, self._cursor_secret)
                rows = await conn.fetch(
                    """
                    SELECT id, created_at, title, score, status
                    FROM (
                      SELECT id, created_at, title, score, status
                      FROM posts
                      WHERE status = $1
                        AND deleted_at IS NULL
                        AND (created_at, id) > ($2, $3::uuid)
                      ORDER BY created_at ASC, id ASC
                      LIMIT $4
                    ) previous_rows
                    ORDER BY created_at DESC, id DESC
                    """,
                    status,
                    created_at,
                    row_id,
                    limit + 1,
                )
                came_backward = True
            else:
                rows = await conn.fetch(
                    """
                    SELECT id, created_at, title, score, status
                    FROM posts
                    WHERE status = $1
                      AND deleted_at IS NULL
                    ORDER BY created_at DESC, id DESC
                    LIMIT $2
                    """,
                    status,
                    limit + 1,
                )
                came_backward = False

        has_extra = len(rows) > limit
        data = [dict(row) for row in rows[:limit]]

        if came_backward:
            has_previous = has_extra
            has_next = bool(data)
        elif after_cursor:
            has_next = has_extra
            has_previous = bool(data)
        else:
            has_next = has_extra
            has_previous = False

        next_cursor = None
        prev_cursor = None
        if data and has_next:
            last = data[-1]
            next_cursor = encode_cursor(last["created_at"], last["id"], filters, self._cursor_secret)
        if data and has_previous:
            first = data[0]
            prev_cursor = encode_cursor(first["created_at"], first["id"], filters, self._cursor_secret)

        return PageResult(
            data=data,
            next_cursor=next_cursor,
            prev_cursor=prev_cursor,
            has_next=has_next,
            has_previous=has_previous,
        )
