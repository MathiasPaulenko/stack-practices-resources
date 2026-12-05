"""Visual pagination walk for terminal capture and manual verification.

Seeds the same deterministic 42-row fixture as correctness_test.py (six rows
per minute, so timestamps deliberately collide), then walks the feed forward
page by page and backward from the middle, printing every row it sees.

Usage:
    pip install "psycopg[binary]"
    python demo_walk.py

Set PG_DSN to override postgresql://postgres:postgres@localhost:55432/postgres.
Set WALK_DELAY=0 to skip the pacing pauses (they exist so terminal recordings
can capture each page as a distinct frame).
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import psycopg

DSN = os.getenv("PG_DSN", "postgresql://postgres:postgres@localhost:55432/postgres")
ROOT = Path(__file__).parent
PAGE = 7
DELAY = float(os.getenv("WALK_DELAY", "1.0"))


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


def fetch_forward(conn, after=None):
    with conn.cursor() as cur:
        if after is None:
            cur.execute(
                """
                SELECT id, created_at, title FROM posts
                WHERE status = 'published' AND deleted_at IS NULL
                ORDER BY created_at DESC, id DESC
                LIMIT %s
                """,
                (PAGE,),
            )
        else:
            cur.execute(
                """
                SELECT id, created_at, title FROM posts
                WHERE status = 'published' AND deleted_at IS NULL
                  AND (created_at, id) < (%s, %s::uuid)
                ORDER BY created_at DESC, id DESC
                LIMIT %s
                """,
                (after[0], after[1], PAGE),
            )
        return cur.fetchall()


def fetch_backward(conn, before):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT id, created_at, title FROM (
              SELECT id, created_at, title FROM posts
              WHERE status = 'published' AND deleted_at IS NULL
                AND (created_at, id) > (%s, %s::uuid)
              ORDER BY created_at ASC, id ASC
              LIMIT %s
            ) previous_rows
            ORDER BY created_at DESC, id DESC
            """,
            (before[0], before[1], PAGE),
        )
        return cur.fetchall()


def show_page(label, rows):
    print(f"\n== {label} ==")
    for row in rows:
        stamp = row[1].strftime("%H:%M")
        print(f"  {stamp}  {str(row[0])[:8]}  {row[2]}")
    time.sleep(DELAY)


def main() -> int:
    with psycopg.connect(DSN) as conn:
        seed_fixture(conn)
        print("demo walk: 42 rows, timestamps repeated in groups of 6, page size 7")
        time.sleep(DELAY)

        forward_pages = []
        after = None
        while True:
            page = fetch_forward(conn, after)
            if not page:
                break
            forward_pages.append(page)
            show_page(f"forward page {len(forward_pages)}", page)
            if len(page) < PAGE:
                break
            after = (page[-1][1], page[-1][0])

        middle = forward_pages[2]
        cursor_row = middle[0]
        print(f"\nbackward from cursor {str(cursor_row[0])[:8]} ({cursor_row[1].strftime('%H:%M')})")
        time.sleep(DELAY)
        previous = fetch_backward(conn, (cursor_row[1], cursor_row[0]))
        show_page("backward page", previous)

        walked = [row for page in forward_pages for row in page]
        ids = [str(row[0]) for row in walked]
        duplicates = len(ids) - len(set(ids))
        backward_matches = [str(r[0]) for r in previous] == [str(r[0]) for r in forward_pages[1]]
        print("\n-- verification --")
        print(f"rows walked forward: {len(ids)}/42")
        print(f"duplicates: {duplicates}")
        print(f"backward page == forward page 2: {backward_matches}")
        return 0 if len(ids) == 42 and duplicates == 0 and backward_matches else 1


if __name__ == "__main__":
    raise SystemExit(main())
