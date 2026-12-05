"""Executable correctness matrix for keyset pagination edge cases.

Usage:
    pip install "psycopg[binary]"
    python correctness_test.py

Set PG_DSN to override postgresql://postgres:postgres@localhost:55432/postgres.
The script reseeds the posts table with a small deterministic fixture.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import sys
from pathlib import Path

import psycopg

DSN = os.getenv("PG_DSN", "postgresql://postgres:postgres@localhost:55432/postgres")
ROOT = Path(__file__).parent
OUT = ROOT / "correctness_results.json"
PAGE = 7


def fetch_forward(conn, after=None, limit=PAGE):
    with conn.cursor() as cur:
        if after is None:
            cur.execute(
                """
                SELECT id, created_at FROM posts
                WHERE status = 'published' AND deleted_at IS NULL
                ORDER BY created_at DESC, id DESC
                LIMIT %s
                """,
                (limit,),
            )
        else:
            cur.execute(
                """
                SELECT id, created_at FROM posts
                WHERE status = 'published' AND deleted_at IS NULL
                  AND (created_at, id) < (%s, %s::uuid)
                ORDER BY created_at DESC, id DESC
                LIMIT %s
                """,
                (after[0], after[1], limit),
            )
        return cur.fetchall()


def fetch_backward(conn, before, limit=PAGE):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, created_at FROM (
              SELECT id, created_at FROM posts
              WHERE status = 'published' AND deleted_at IS NULL
                AND (created_at, id) > (%s, %s::uuid)
              ORDER BY created_at ASC, id ASC
              LIMIT %s
            ) previous_rows
            ORDER BY created_at DESC, id DESC
            """,
            (before[0], before[1], limit),
        )
        return cur.fetchall()


def seed_fixture(conn) -> None:
    schema = (ROOT / "schema.sql").read_text()
    with conn.cursor() as cur:
        cur.execute(schema)
        cur.execute("TRUNCATE posts")
        cur.execute(
            """
            INSERT INTO posts (id, created_at, title, score, status, deleted_at)
            SELECT
              gen_random_uuid(),
              TIMESTAMPTZ '2026-01-01 00:00:00+00'
                + (floor(g / 6.0)::int * interval '1 minute'),
              'fixture-' || g,
              mod(g * 17, 25),
              'published',
              NULL
            FROM generate_series(1, 42) AS g
            """
        )
    conn.commit()


def paginate_all(conn):
    rows = []
    after = None
    for _ in range(20):
        page = fetch_forward(conn, after)
        if not page:
            break
        rows.extend(page)
        if len(page) < PAGE:
            break
        after = (page[-1][1], page[-1][0])
    return rows


def test_duplicate_timestamps(conn) -> str:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, created_at FROM posts
            WHERE status = 'published' AND deleted_at IS NULL
            ORDER BY created_at DESC, id DESC
            """
        )
        expected = cur.fetchall()
    actual = paginate_all(conn)
    expected_ids = [str(row[0]) for row in expected]
    actual_ids = [str(row[0]) for row in actual]
    duplicates = len(actual_ids) - len(set(actual_ids))
    skips = len(set(expected_ids) - set(actual_ids))
    ok = actual_ids == expected_ids and duplicates == 0 and skips == 0
    return f"{'PASS' if ok else 'FAIL'} duplicate timestamps: {len(actual_ids)}/{len(expected_ids)} rows, {duplicates} duplicates, {skips} skips"


def test_backward(conn) -> str:
    first = fetch_forward(conn)
    second = fetch_forward(conn, (first[-1][1], first[-1][0]))
    third = fetch_forward(conn, (second[-1][1], second[-1][0]))
    back = fetch_backward(conn, (third[0][1], third[0][0]))
    ok = [str(row[0]) for row in back[:PAGE]] == [str(row[0]) for row in second]
    return f"{'PASS' if ok else 'FAIL'} backward navigation: previous page matches forward page 2 exactly"


def test_null_sort_keys(conn) -> str:
    with conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS nullable_posts")
        cur.execute(
            """
            CREATE TABLE nullable_posts (
              id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
              created_at TIMESTAMPTZ NULL
            )
            """
        )
        cur.execute(
            """
            INSERT INTO nullable_posts (created_at)
            SELECT CASE WHEN g <= 4 THEN NULL ELSE TIMESTAMPTZ '2026-01-01' + (g * interval '1 minute') END
            FROM generate_series(1, 14) AS g
            """
        )
        cur.execute(
            """
            SELECT id, created_at FROM nullable_posts
            ORDER BY created_at DESC NULLS LAST, id DESC
            LIMIT 5
            """
        )
        first = cur.fetchall()
        cur.execute(
            """
            SELECT id, created_at FROM nullable_posts
            WHERE (created_at, id) < (%s, %s::uuid)
            ORDER BY created_at DESC NULLS LAST, id DESC
            LIMIT 20
            """,
            (first[-1][1], first[-1][0]),
        )
        plain_rows = cur.fetchall()
        plain_nulls = sum(1 for row in plain_rows if row[1] is None)

        cur.execute("SELECT COUNT(*) FROM nullable_posts WHERE created_at IS NULL")
        total_nulls = cur.fetchone()[0]

        fixed_rows = []
        cur.execute(
            """
            SELECT id, created_at, sort_created_at FROM (
              SELECT id, created_at,
                COALESCE(created_at, TIMESTAMPTZ '0001-01-01 00:00:00+00') AS sort_created_at
              FROM nullable_posts
            ) sortable
            ORDER BY sort_created_at DESC, id DESC
            LIMIT 5
            """
        )
        page = cur.fetchall()
        fixed_rows.extend(page)
        while len(page) == 5:
            last = page[-1]
            cur.execute(
                """
                SELECT id, created_at, sort_created_at FROM (
                  SELECT id, created_at,
                    COALESCE(created_at, TIMESTAMPTZ '0001-01-01 00:00:00+00') AS sort_created_at
                  FROM nullable_posts
                ) sortable
                WHERE (sort_created_at, id) < (%s, %s::uuid)
                ORDER BY sort_created_at DESC, id DESC
                LIMIT 5
                """,
                (last[2], last[0]),
            )
            page = cur.fetchall()
            fixed_rows.extend(page)
        fixed_nulls = sum(1 for row in fixed_rows if row[1] is None)
    conn.commit()
    ok = plain_nulls == 0 and fixed_nulls == total_nulls == 4
    return f"{'PASS' if ok else 'FAIL'} NULL sort keys: tuple comparison returned {plain_nulls}/4 NULL rows; coalesced NULL handling returned {fixed_nulls}/4"


def test_mixed_direction(conn) -> str:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, score FROM posts
            WHERE status = 'published' AND deleted_at IS NULL
            ORDER BY score DESC, id ASC
            """
        )
        expected = [str(row[0]) for row in cur.fetchall()]
        cur.execute(
            """
            SELECT id, score FROM posts
            WHERE status = 'published' AND deleted_at IS NULL
            ORDER BY score DESC, id ASC
            LIMIT %s
            """,
            (PAGE,),
        )
        actual_rows = cur.fetchall()
        while len(actual_rows) < len(expected) and actual_rows:
            last = actual_rows[-1]
            cur.execute(
                """
                SELECT id, score FROM posts
                WHERE status = 'published' AND deleted_at IS NULL
                  AND (score < %s OR (score = %s AND id > %s::uuid))
                ORDER BY score DESC, id ASC
                LIMIT %s
                """,
                (last[1], last[1], last[0], PAGE),
            )
            page = cur.fetchall()
            if not page:
                break
            actual_rows.extend(page)
    actual = [str(row[0]) for row in actual_rows[: len(expected)]]
    ok = actual == expected
    return f"{'PASS' if ok else 'FAIL'} mixed direction: expanded condition matched {len(actual)}/{len(expected)} rows in baseline order"


def signed_cursor(filters: dict, secret: str) -> str:
    canonical = json.dumps(filters, sort_keys=True, separators=(",", ":"))
    digest = hashlib.sha256(canonical.encode()).hexdigest()[:16]
    body = base64.urlsafe_b64encode(json.dumps({"filters": digest}).encode()).decode().rstrip("=")
    signature = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{body}.{signature}"


def cursor_valid(cursor: str, filters: dict, secret: str) -> bool:
    try:
        body, signature = cursor.split(".", 1)
        expected_sig = hmac.new(secret.encode(), body.encode(), hashlib.sha256).hexdigest()[:32]
        if not hmac.compare_digest(signature, expected_sig):
            return False
        payload = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        canonical = json.dumps(filters, sort_keys=True, separators=(",", ":"))
        return payload["filters"] == hashlib.sha256(canonical.encode()).hexdigest()[:16]
    except Exception:
        return False


def test_filter_binding(conn) -> str:
    secret = "correctness-test-secret"
    token = signed_cursor({"status": "published"}, secret)
    valid_same = cursor_valid(token, {"status": "published"}, secret)
    valid_changed = cursor_valid(token, {"status": "draft"}, secret)
    ok = valid_same and not valid_changed
    return f"{'PASS' if ok else 'FAIL'} filter binding: published cursor accepted for published and rejected for draft"


def test_delete_and_late_insert(conn) -> str:
    first = fetch_forward(conn)
    cursor = (first[-1][1], first[-1][0])
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE posts SET deleted_at = now()
            WHERE id = %s::uuid
            RETURNING id
            """,
            (str(first[2][0]),),
        )
        deleted_id = str(cur.fetchone()[0])
        cur.execute(
            """
            INSERT INTO posts (created_at, title, score, status, deleted_at)
            VALUES (%s, 'late-commit-row', 1, 'published', NULL)
            RETURNING id
            """,
            (first[-1][1],),
        )
        late_id = str(cur.fetchone()[0])
    conn.commit()

    seen = []
    after = cursor
    for _ in range(10):
        page = fetch_forward(conn, after)
        if not page:
            break
        seen.extend(str(row[0]) for row in page)
        if len(page) < PAGE:
            break
        after = (page[-1][1], page[-1][0])
    ok = deleted_id not in seen and late_id not in seen and len(seen) == len(set(seen))
    return f"{'PASS' if ok else 'FAIL'} deletes and late inserts: deleted row absent, older late row stayed behind the cursor, 0 duplicates"


def main() -> int:
    with psycopg.connect(DSN, autocommit=False) as conn:
        seed_fixture(conn)
        lines = [
            test_duplicate_timestamps(conn),
            test_backward(conn),
            test_null_sort_keys(conn),
            test_mixed_direction(conn),
            test_filter_binding(conn),
            test_delete_and_late_insert(conn),
        ]
    output = "\n".join(lines)
    OUT.write_text(json.dumps({"results": lines}, indent=2))
    print(output)
    print(f"\nWrote {OUT.name}")
    return 0 if all(line.startswith("PASS") for line in lines) else 1


if __name__ == "__main__":
    sys.exit(main())
