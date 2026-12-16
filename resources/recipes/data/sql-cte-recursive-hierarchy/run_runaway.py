#!/usr/bin/env python3
"""Measure what each engine actually does with an unguarded recursive CTE on cyclic data.

The fixture is the dirty graph from the harness: 1 -> 12 -> 3 -> 2 -> 1.
No depth predicate, no cycle guard, no engine hint. The query cannot terminate
by itself; the question is what each engine does about it.
"""

from __future__ import annotations

import json
import sqlite3
import sys
import threading
import time
from pathlib import Path

import psycopg
import pymssql
import pymysql

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)

METHODOLOGY_DATE = "2026-12-16"
TIMEOUT_SECONDS = 10

DIRTY_ROWS = [
    (1, 2, "Root"),
    (12, 1, "Node 12"),
    (3, 12, "Node 3"),
    (2, 3, "Node 2"),
]

UNGUARDED = """
WITH RECURSIVE t AS (
    SELECT id, parent_id, 1 AS depth
    FROM graph_nodes
    WHERE id = 1

    UNION ALL

    SELECT n.id, n.parent_id, t.depth + 1
    FROM graph_nodes n
    INNER JOIN t ON n.parent_id = t.id
)
SELECT count(*) FROM t
"""

UNGUARDED_SQLSERVER = UNGUARDED.replace("WITH RECURSIVE", "WITH")


def elapsed_ms(start: float) -> int:
    return round((time.perf_counter() - start) * 1000)


def run_postgres() -> dict:
    conn = psycopg.connect(
        host="localhost", port=15432, user="postgres",
        password="sqlcte-pass", dbname="sqlcte", autocommit=True,
    )
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS graph_nodes")
    cur.execute("CREATE TABLE graph_nodes (id INT PRIMARY KEY, parent_id INT NULL, name VARCHAR(100) NOT NULL)")
    cur.executemany("INSERT INTO graph_nodes VALUES (%s, %s, %s)", DIRTY_ROWS)

    cur.execute(f"SET statement_timeout = '{TIMEOUT_SECONDS}s'")
    start = time.perf_counter()
    error = None
    try:
        cur.execute(UNGUARDED)
        cur.fetchall()
    except Exception as exc:  # noqa: BLE001 - the error text is the measurement
        error = str(exc).strip()
    outcome = {
        "outcome": "killed_by_statement_timeout" if error and "statement timeout" in error else "unexpected",
        "elapsed_ms": elapsed_ms(start),
        "timeout_s": TIMEOUT_SECONDS,
        "error": error,
    }

    # Control probe: the same traversal with a depth cap of 100,000 terminates fine,
    # which shows the engine iterates the cycle at speed instead of rejecting it.
    cur.execute("SET statement_timeout = '60s'")
    capped = UNGUARDED.replace("SELECT count(*) FROM t", "SELECT count(*) FROM t").replace(
        "INNER JOIN t ON n.parent_id = t.id", "INNER JOIN t ON n.parent_id = t.id WHERE t.depth < 100000"
    )
    start = time.perf_counter()
    cur.execute(capped)
    count = cur.fetchone()[0]
    outcome["capped_100k"] = {"rows": count, "elapsed_ms": elapsed_ms(start)}

    cur.execute("DROP TABLE IF EXISTS graph_nodes")
    conn.close()
    return outcome


def run_mysql() -> dict:
    conn = pymysql.connect(
        host="localhost", port=13306, user="root", password="sqlcte-pass", database="sqlcte", autocommit=True,
    )
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS graph_nodes")
    cur.execute("CREATE TABLE graph_nodes (id INT PRIMARY KEY, parent_id INT NULL, name VARCHAR(100) NOT NULL)")
    cur.executemany("INSERT INTO graph_nodes VALUES (%s, %s, %s)", DIRTY_ROWS)

    cur.execute("SELECT @@cte_max_recursion_depth")
    cap = cur.fetchone()[0]
    start = time.perf_counter()
    error = None
    try:
        cur.execute(UNGUARDED)
        cur.fetchall()
    except Exception as exc:  # noqa: BLE001 - the error text is the measurement
        error = str(exc).strip()
    outcome = {
        "outcome": "engine_cap_error" if error else "unexpected",
        "elapsed_ms": elapsed_ms(start),
        "cap": f"cte_max_recursion_depth = {cap}",
        "error": error,
    }
    cur.execute("DROP TABLE IF EXISTS graph_nodes")
    conn.close()
    return outcome


def run_sqlite() -> dict:
    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    cur.execute("CREATE TABLE graph_nodes (id INT PRIMARY KEY, parent_id INT, name TEXT NOT NULL)")
    cur.executemany("INSERT INTO graph_nodes VALUES (?, ?, ?)", DIRTY_ROWS)

    # SQLite has no recursion cap and no statement timeout. The only honest way to
    # stop the query is an external interrupt after TIMEOUT_SECONDS wall time.
    def killer():
        time.sleep(TIMEOUT_SECONDS)
        conn.interrupt()

    thread = threading.Thread(target=killer, daemon=True)
    start = time.perf_counter()
    error = None
    thread.start()
    try:
        cur.execute(UNGUARDED)
        cur.fetchall()
    except Exception as exc:  # noqa: BLE001 - the error text is the measurement
        error = str(exc).strip()
    outcome = {
        "outcome": "killed_externally" if error else "unexpected",
        "elapsed_ms": elapsed_ms(start),
        "timeout_s": TIMEOUT_SECONDS,
        "error": error,
        "note": "SQLite has no recursion cap and no statement timeout; sqlite3 interrupt() after the timeout is an external kill, not engine behavior",
    }

    start = time.perf_counter()
    capped = UNGUARDED.replace(
        "INNER JOIN t ON n.parent_id = t.id", "INNER JOIN t ON n.parent_id = t.id WHERE t.depth < 100000"
    )
    cur.execute(capped)
    count = cur.fetchone()[0]
    outcome["capped_100k"] = {"rows": count, "elapsed_ms": elapsed_ms(start)}
    conn.close()
    return outcome


def run_sqlserver() -> dict:
    conn = pymssql.connect(host="localhost", port=11433, user="sa", password="Sqlcte!Passw0rd", database="sqlcte", autocommit=True)
    cur = conn.cursor()
    cur.execute("IF OBJECT_ID('graph_nodes', 'U') IS NOT NULL DROP TABLE graph_nodes")
    cur.execute("CREATE TABLE graph_nodes (id INT PRIMARY KEY, parent_id INT NULL, name VARCHAR(100) NOT NULL)")
    cur.executemany("INSERT INTO graph_nodes VALUES (%s, %s, %s)", DIRTY_ROWS)

    start = time.perf_counter()
    error = None
    try:
        cur.execute(UNGUARDED_SQLSERVER)
        cur.fetchall()
    except Exception as exc:  # noqa: BLE001 - the error text is the measurement
        error = str(exc).strip()
    outcome = {
        "outcome": "engine_cap_error" if error else "unexpected",
        "elapsed_ms": elapsed_ms(start),
        "cap": "MAXRECURSION default 100",
        "error": error,
    }
    cur.execute("IF OBJECT_ID('graph_nodes', 'U') IS NOT NULL DROP TABLE graph_nodes")
    conn.close()
    return outcome


def main() -> int:
    results = {
        "postgres": run_postgres(),
        "mysql": run_mysql(),
        "sqlite": run_sqlite(),
        "sqlserver": run_sqlserver(),
    }
    payload = {
        "methodology": {
            "date": METHODOLOGY_DATE,
            "fixture": "dirty graph 1 -> 12 -> 3 -> 2 -> 1 (cycle back to the root)",
            "query": "unguarded recursive traversal, count(*) over the result; no depth predicate, no cycle guard, no MAXRECURSION hint",
            "command": "docker compose up -d --wait && python run_runaway.py",
            "caveat": "elapsed times are single-run wall times in local containers; the durable facts are the outcomes and the verbatim error texts",
        },
        "results": results,
    }
    out = RESULTS / "runaway.json"
    out.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    for engine, row in results.items():
        print(f"{engine}: {row['outcome']} in {row['elapsed_ms']} ms")
    return 0


if __name__ == "__main__":
    sys.exit(main())
