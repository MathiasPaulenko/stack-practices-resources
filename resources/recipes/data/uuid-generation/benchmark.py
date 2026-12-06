"""Measure PostgreSQL B-tree insertion cost for random UUIDv4 vs ordered UUIDv7 keys.

Usage:
    pip install -r requirements.txt
    docker compose up -d
    python benchmark.py

Set PG_DSN to override postgresql://postgres:postgres@localhost:55433/postgres.
Set UUID_BENCH_ROWS or UUID_BENCH_RUNS to change the workload.
"""

from __future__ import annotations

import csv
import json
import os
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

DSN = os.getenv("PG_DSN", "postgresql://postgres:postgres@localhost:55433/postgres")
ROW_COUNT = int(os.getenv("UUID_BENCH_ROWS", "500000"))
CHUNK_SIZE = int(os.getenv("UUID_BENCH_CHUNK", "2000"))
RUNS_PER_TREATMENT = int(os.getenv("UUID_BENCH_RUNS", "2"))
ROOT = Path(__file__).parent
JSON_OUT = ROOT / "benchmark_results.json"
CSV_OUT = ROOT / "benchmark_summary.csv"
PAYLOAD = "x" * 96


def seed_keys(conn: psycopg.Connection) -> None:
    """Create the key corpus before any timed insert starts."""
    print(f"Pregenerating {ROW_COUNT:,} v4 and v7 keys...", flush=True)
    with conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS bench_keys_v4, bench_keys_v7")
        cur.execute(
            """
            CREATE UNLOGGED TABLE bench_keys_v4 (
              seq BIGINT PRIMARY KEY,
              id UUID NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE UNLOGGED TABLE bench_keys_v7 (
              seq BIGINT PRIMARY KEY,
              id UUID NOT NULL
            )
            """
        )
        cur.execute(
            """
            INSERT INTO bench_keys_v4 (seq, id)
            SELECT g, gen_random_uuid()
            FROM generate_series(1, %s) AS g
            """,
            (ROW_COUNT,),
        )
        cur.execute(
            """
            INSERT INTO bench_keys_v7 (seq, id)
            SELECT g, uuidv7()
            FROM generate_series(1, %s) AS g
            """,
            (ROW_COUNT,),
        )


def load_keys(conn: psycopg.Connection) -> dict[str, list]:
    keys: dict[str, list] = {}
    with conn.cursor() as cur:
        # v4 rows are consumed in generation order, which is effectively random key order.
        cur.execute("SELECT seq, id FROM bench_keys_v4 ORDER BY seq")
        keys["v4"] = cur.fetchall()
        # v7 rows are consumed in key order, matching the best-case time-ordered write path.
        cur.execute("SELECT seq, id FROM bench_keys_v7 ORDER BY id")
        keys["v7"] = cur.fetchall()
    return keys


def reset_target(cur: psycopg.Cursor) -> None:
    cur.execute("DROP TABLE IF EXISTS bench_target")
    cur.execute(
        """
        CREATE TABLE bench_target (
          id UUID PRIMARY KEY,
          insert_seq BIGINT NOT NULL,
          payload TEXT NOT NULL
        )
        """
    )


def insert_rows(cur: psycopg.Cursor, rows: list) -> float:
    start = time.perf_counter()
    query = """
        INSERT INTO bench_target (id, insert_seq, payload)
        SELECT id, seq, %s
        FROM unnest(%s::uuid[], %s::bigint[]) AS batch(id, seq)
    """
    for offset in range(0, len(rows), CHUNK_SIZE):
        chunk = rows[offset : offset + CHUNK_SIZE]
        ids = [row["id"] for row in chunk]
        seqs = [row["seq"] for row in chunk]
        cur.execute(query, (PAYLOAD, ids, seqs))
    return (time.perf_counter() - start) * 1000


def wal_bytes(cur: psycopg.Cursor) -> int:
    cur.execute("SELECT wal_bytes FROM pg_stat_wal")
    return int(cur.fetchone()["wal_bytes"])


def collect_stats(cur: psycopg.Cursor) -> dict:
    cur.execute(
        """
        SELECT
          pg_relation_size('bench_target') AS table_bytes,
          pg_relation_size('bench_target_pkey') AS index_bytes,
          pg_total_relation_size('bench_target') AS total_bytes
        """
    )
    sizes = dict(cur.fetchone())
    cur.execute("SELECT * FROM pgstatindex('bench_target_pkey')")
    index = dict(cur.fetchone())
    return sizes | index


def run_once(cur: psycopg.Cursor, rows: list, treatment: str, run_index: int) -> dict:
    reset_target(cur)
    cur.execute("CHECKPOINT")
    wal_before = wal_bytes(cur)
    elapsed_ms = insert_rows(cur, rows)
    wal_after = wal_bytes(cur)
    stats = collect_stats(cur)
    return {
        "run_index": run_index,
        "treatment": treatment,
        "rows": len(rows),
        "elapsed_ms": round(elapsed_ms, 3),
        "rows_per_second": round(len(rows) / (elapsed_ms / 1000), 1),
        "wal_bytes": wal_after - wal_before,
        **stats,
    }


def summarize(runs: list[dict]) -> dict:
    summary = {}
    for treatment in ("v4", "v7"):
        treatment_runs = [run for run in runs if run["treatment"] == treatment]
        summary[treatment] = {
            "runs": len(treatment_runs),
            "median_elapsed_ms": round(statistics.median(run["elapsed_ms"] for run in treatment_runs), 3),
            "median_rows_per_second": round(statistics.median(run["rows_per_second"] for run in treatment_runs), 1),
            "median_index_bytes": int(statistics.median(run["index_bytes"] for run in treatment_runs)),
            "median_wal_bytes": int(statistics.median(run["wal_bytes"] for run in treatment_runs)),
            "median_avg_leaf_density": round(statistics.median(run["avg_leaf_density"] for run in treatment_runs), 2),
            "median_leaf_fragmentation": round(statistics.median(run["leaf_fragmentation"] for run in treatment_runs), 2),
            "median_tree_level": int(statistics.median(run["tree_level"] for run in treatment_runs)),
        }
    v4 = summary["v4"]
    v7 = summary["v7"]

    def ratio(numerator: float, denominator: float) -> float | None:
        if denominator == 0:
            return None
        return round(numerator / denominator, 2)

    summary["v4_vs_v7"] = {
        "insert_time_ratio": ratio(v4["median_elapsed_ms"], v7["median_elapsed_ms"]),
        "wal_ratio": ratio(v4["median_wal_bytes"], v7["median_wal_bytes"]),
        "index_size_ratio": ratio(v4["median_index_bytes"], v7["median_index_bytes"]),
    }
    return summary


def write_csv(runs: list[dict]) -> None:
    fields = [
        "run_index",
        "treatment",
        "rows",
        "elapsed_ms",
        "rows_per_second",
        "wal_bytes",
        "table_bytes",
        "index_bytes",
        "total_bytes",
        "tree_level",
        "leaf_pages",
        "internal_pages",
        "avg_leaf_density",
        "leaf_fragmentation",
    ]
    with CSV_OUT.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for run in runs:
            writer.writerow({field: run[field] for field in fields})


def main() -> int:
    started = datetime.now(timezone.utc)
    with psycopg.connect(DSN, autocommit=True, row_factory=dict_row) as conn:
        with conn.cursor() as cur:
            cur.execute("SET synchronous_commit = off")
            cur.execute("CREATE EXTENSION IF NOT EXISTS pgstattuple")
            seed_keys(conn)
            keys = load_keys(conn)
            cur.execute("SELECT version() AS version")
            pg_version = cur.fetchone()["version"]

            order = ["v4", "v7", "v7", "v4"][: RUNS_PER_TREATMENT * 2]
            if RUNS_PER_TREATMENT != 2:
                order = (["v4", "v7"] * RUNS_PER_TREATMENT)[: RUNS_PER_TREATMENT * 2]

            runs = []
            for index, treatment in enumerate(order, start=1):
                print(f"Run {index}/{len(order)}: inserting {ROW_COUNT:,} {treatment} keys...", flush=True)
                run = run_once(cur, keys[treatment], treatment, index)
                runs.append(run)
                print(
                    f"  {run['elapsed_ms']:.0f} ms, {run['rows_per_second']:,.0f} rows/s, "
                    f"index {run['index_bytes'] / 1024 / 1024:.1f} MiB, "
                    f"leaf density {run['avg_leaf_density']}%, fragmentation {run['leaf_fragmentation']}%",
                    flush=True,
                )

        payload = {
            "measured_at": started.isoformat(timespec="seconds"),
            "postgres_version": pg_version,
            "docker_image": "postgres:18-alpine",
            "machine": "Docker Desktop on Windows 11; container defaults except published port 55433",
            "rows_per_run": ROW_COUNT,
            "chunk_size": CHUNK_SIZE,
            "runs_per_treatment": RUNS_PER_TREATMENT,
            "treatment_order": order,
            "payload_bytes": len(PAYLOAD.encode("utf-8")),
            "key_width": "UUID type in both treatments (16 bytes plus tuple/index overhead)",
            "key_generation": "Keys were written to unlogged staging tables before timing. v4 insert order was generation order; v7 insert order was ascending key order, which is the best-case ordered-write path rather than jittered multi-writer traffic.",
            "session_settings": ["synchronous_commit = off"],
            "runs": runs,
            "summary": summarize(runs),
        }
        JSON_OUT.write_text(json.dumps(payload, indent=2) + "\n")
        write_csv(runs)

    print(json.dumps(payload["summary"], indent=2))
    print(f"Wrote {JSON_OUT.name} and {CSV_OUT.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
