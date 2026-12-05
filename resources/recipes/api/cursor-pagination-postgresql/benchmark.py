"""Measure OFFSET vs keyset pagination on a real PostgreSQL table.

Usage:
    pip install "psycopg[binary]"
    python benchmark.py

Set PG_DSN to override postgresql://postgres:postgres@localhost:55432/postgres.
The script reseeds the posts table.
"""

from __future__ import annotations

import json
import os
import re
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

import psycopg

DSN = os.getenv("PG_DSN", "postgresql://postgres:postgres@localhost:55432/postgres")
ROW_COUNT = 1_200_000
PAGE_SIZE = 20
DEPTHS = [0, 10_000, 100_000, 1_000_000]
RUNS = 3
ROOT = Path(__file__).parent
OUT = ROOT / "benchmark_results.json"
PLAN_OUT = ROOT / "benchmark_plan_100k.txt"


def execution_time_ms(plan_lines: list[str]) -> float:
    for line in plan_lines:
        match = re.search(r"Execution Time: ([0-9.]+) ms", line)
        if match:
            return float(match.group(1))
    raise RuntimeError("Execution Time not found in EXPLAIN output")


def explain(cur: psycopg.Cursor, query: str, params: tuple = ()) -> tuple[float, list[str]]:
    cur.execute("EXPLAIN (ANALYZE, BUFFERS) " + query, params)
    lines = [row[0] for row in cur.fetchall()]
    return execution_time_ms(lines), lines


def median_time(cur: psycopg.Cursor, query: str, params: tuple = ()) -> tuple[float, list[str]]:
    samples: list[float] = []
    last_plan: list[str] = []
    for _ in range(RUNS):
        elapsed, last_plan = explain(cur, query, params)
        samples.append(elapsed)
    return statistics.median(samples), last_plan


def seed(conn: psycopg.Connection) -> None:
    schema = (ROOT / "schema.sql").read_text()
    with conn.cursor() as cur:
        cur.execute(schema)
        cur.execute("TRUNCATE posts")
        cur.execute("SET synchronous_commit = off")
        print(f"Seeding {ROW_COUNT:,} rows...", flush=True)
        cur.execute(
            """
            INSERT INTO posts (id, created_at, title, score, status, deleted_at)
            SELECT
              gen_random_uuid(),
              TIMESTAMPTZ '2026-01-01 00:00:00+00'
                + (floor(g / 10.0)::int * interval '1 second'),
              'post-' || g,
              mod(g * 37, 1000),
              CASE WHEN mod(g, 20) = 0 THEN 'draft' ELSE 'published' END,
              CASE WHEN mod(g, 50) = 0 THEN now() ELSE NULL END
            FROM generate_series(1, %s) AS g
            """,
            (ROW_COUNT,),
        )
        cur.execute("ANALYZE posts")
    conn.commit()


def main() -> int:
    with psycopg.connect(DSN, autocommit=False) as conn:
        seed(conn)
        results = []
        raw_plans: dict[str, list[str]] = {}

        with conn.cursor() as cur:
            cur.execute("SELECT version()")
            pg_version = cur.fetchone()[0]

            for depth in DEPTHS:
                offset_query = """
                    SELECT id, created_at, title
                    FROM posts
                    WHERE status = 'published' AND deleted_at IS NULL
                    ORDER BY created_at DESC, id DESC
                    LIMIT %s OFFSET %s
                """
                offset_ms, offset_plan = median_time(cur, offset_query, (PAGE_SIZE, depth))

                if depth == 0:
                    keyset_query = """
                        SELECT id, created_at, title
                        FROM posts
                        WHERE status = 'published' AND deleted_at IS NULL
                        ORDER BY created_at DESC, id DESC
                        LIMIT %s
                    """
                    params: tuple = (PAGE_SIZE,)
                else:
                    cur.execute(
                        """
                        SELECT created_at, id
                        FROM posts
                        WHERE status = 'published' AND deleted_at IS NULL
                        ORDER BY created_at DESC, id DESC
                        OFFSET %s LIMIT 1
                        """,
                        (depth - 1,),
                    )
                    cursor_created_at, cursor_id = cur.fetchone()
                    keyset_query = """
                        SELECT id, created_at, title
                        FROM posts
                        WHERE status = 'published' AND deleted_at IS NULL
                          AND (created_at, id) < (%s, %s::uuid)
                        ORDER BY created_at DESC, id DESC
                        LIMIT %s
                    """
                    params = (cursor_created_at, cursor_id, PAGE_SIZE)

                keyset_ms, keyset_plan = median_time(cur, keyset_query, params)
                ratio = offset_ms / keyset_ms if keyset_ms else None
                results.append(
                    {
                        "depth": depth,
                        "offset_ms": round(offset_ms, 3),
                        "keyset_ms": round(keyset_ms, 3),
                        "speedup": round(ratio, 1) if ratio else None,
                    }
                )
                if depth == 100_000:
                    raw_plans["offset"] = offset_plan
                    raw_plans["keyset"] = keyset_plan

        payload = {
            "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "postgres_version": pg_version,
            "row_count": ROW_COUNT,
            "page_size": PAGE_SIZE,
            "runs_per_query": RUNS,
            "filter": "status = 'published' AND deleted_at IS NULL",
            "machine": "local Docker Desktop on Windows, postgres:17-alpine",
            "results": results,
        }
        OUT.write_text(json.dumps(payload, indent=2))
        PLAN_OUT.write_text(
            "OFFSET plan at depth 100,000\n"
            + "\n".join(raw_plans["offset"])
            + "\n\nKEYSET plan at depth 100,000\n"
            + "\n".join(raw_plans["keyset"])
            + "\n"
        )

    print(json.dumps(payload, indent=2))
    print(f"\nWrote {OUT.name} and {PLAN_OUT.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
