#!/usr/bin/env python3
"""Measure what a parent_id index buys in recursive subtree traversal."""

from __future__ import annotations

import json
import re
import statistics
import sys
from pathlib import Path

import psycopg

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)

METHODOLOGY_DATE = "2026-12-16"
SIZES = [1_000, 10_000, 100_000]
SHAPES = [
    {"name": "selective", "start_id": 500, "label": "deep selective subtree"},
    {"name": "broad", "start_id": 2, "label": "broad subtree under node 2"},
]
RUNS = 7


def connect():
    return psycopg.connect(
        host="localhost",
        port=15432,
        user="postgres",
        password="sqlcte-pass",
        dbname="sqlcte",
        autocommit=True,
    )


def build(cur, rows: int, indexed: bool) -> None:
    cur.execute("DROP TABLE IF EXISTS bench_nodes")
    cur.execute("CREATE TABLE bench_nodes (id INT PRIMARY KEY, parent_id INT NULL)")
    cur.execute(
        """
        INSERT INTO bench_nodes
        SELECT i, CASE WHEN i = 1 THEN NULL ELSE ((i - 2) / 8) + 1 END
        FROM generate_series(1, %s) AS i
        """,
        (rows,),
    )
    if indexed:
        cur.execute("CREATE INDEX idx_bench_nodes_parent ON bench_nodes(parent_id)")
    cur.execute("ANALYZE bench_nodes")


def recursive_query(start_id: int) -> str:
    return f"""
WITH RECURSIVE tree AS (
    SELECT id, parent_id, 1 AS depth
    FROM bench_nodes
    WHERE id = {start_id}

    UNION ALL

    SELECT n.id, n.parent_id, t.depth + 1
    FROM bench_nodes n
    INNER JOIN tree t ON n.parent_id = t.id
)
SELECT count(*) FROM tree
"""


def measure(cur, start_id: int) -> dict:
    explain = "EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF, SUMMARY ON) " + recursive_query(start_id)
    for _ in range(2):
        cur.execute(explain)
        cur.fetchall()

    times = []
    last_plan = ""
    for _ in range(RUNS):
        cur.execute(explain)
        plan_rows = cur.fetchall()
        last_plan = "\n".join(row[0] for row in plan_rows)
        match = re.search(r"Execution Time: ([0-9.]+) ms", last_plan)
        if not match:
            raise RuntimeError("Execution Time not found in EXPLAIN output")
        times.append(float(match.group(1)))

    cur.execute(recursive_query(start_id))
    descendants = cur.fetchone()[0]
    recursive_loops = None
    loops_match = re.search(r"Recursive Union \(actual rows=\d+ loops=1\).*?Hash Join \(actual rows=\d+ loops=(\d+)\)", last_plan, re.S)
    nested_match = re.search(r"Recursive Union \(actual rows=\d+ loops=1\).*?Nested Loop \(actual rows=\d+ loops=(\d+)\)", last_plan, re.S)
    if loops_match or nested_match:
        recursive_loops = int((loops_match or nested_match).group(1))

    if "Nested Loop" in last_plan:
        join_shape = "nested loop + parent_id index scan"
    elif "Hash Join" in last_plan:
        join_shape = "hash join + sequential scan"
    else:
        join_shape = "other"

    return {
        "descendants": descendants,
        "median_ms": round(statistics.median(times), 3),
        "runs_ms": [round(value, 3) for value in times],
        "recursive_iterations": recursive_loops,
        "join_shape": join_shape,
        "plan": last_plan,
    }


def main() -> int:
    conn = connect()
    cur = conn.cursor()
    results = []

    for rows in SIZES:
        for shape in SHAPES:
            entry = {
                "table_rows": rows,
                "shape": shape["name"],
                "shape_label": shape["label"],
                "start_id": shape["start_id"],
            }
            measurements = {}
            for indexed in [False, True]:
                build(cur, rows, indexed)
                key = "indexed" if indexed else "no_index"
                measurements[key] = measure(cur, shape["start_id"])
            entry.update(measurements)
            entry["speedup"] = round(measurements["no_index"]["median_ms"] / measurements["indexed"]["median_ms"], 2)
            if entry["no_index"]["descendants"] != entry["indexed"]["descendants"]:
                raise RuntimeError("indexed and unindexed runs returned different descendant counts")
            results.append(entry)

    cur.execute("DROP TABLE IF EXISTS bench_nodes")
    conn.close()

    payload = {
        "methodology": {
            "date": METHODOLOGY_DATE,
            "engine": "PostgreSQL 16 in postgres:16 Docker container",
            "command": "docker compose up -d --wait && python run_benchmark.py",
            "dataset": "deterministic fanout-8 adjacency tree; parent of i is ((i - 2) / 8) + 1",
            "measurement": "median PostgreSQL Execution Time from EXPLAIN (ANALYZE, COSTS OFF, TIMING OFF), 7 runs after 2 warmups",
            "caveat": "single-container local benchmark; use it to compare shapes, not as a universal production SLA",
        },
        "results": results,
    }
    out = RESULTS / "benchmark.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    for row in results:
        print(
            f"{row['table_rows']:>6} rows {row['shape']:>9}: "
            f"{row['no_index']['median_ms']} ms without index, "
            f"{row['indexed']['median_ms']} ms with index "
            f"({row['speedup']}x)"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
