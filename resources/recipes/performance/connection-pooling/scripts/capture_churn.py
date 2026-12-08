"""Focused churn experiment: per-operation backend pid over time, direct vs pooled.

The server-side pg_stat_activity sampler cannot capture connection churn:
direct connections live only a few milliseconds, so instantaneous counts miss
most of them. The truthful measurement is client-side: every operation knows
which backend pid served it and when it completed. This script records
(completion_offset_ms, backend_pid) per operation for both modes and writes
results/churn-evidence.json.
"""

import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "python"))

import psycopg
from psycopg_pool import ConnectionPool

PG_HOST = os.environ.get("PGHOST", "postgres")
PG_PORT = os.environ.get("PGPORT", "5432")
BASE = f"host={PG_HOST} port={PG_PORT} dbname=bench user=bench password=bench"
CONNINFO = BASE + " application_name=pool_bench"

OPERATIONS = 240
CONCURRENCY = 12


def run(mode):
    started = time.perf_counter()
    completions = []
    lock = threading.Lock()

    if mode == "pooled":
        pool = ConnectionPool(CONNINFO, min_size=CONCURRENCY, max_size=CONCURRENCY, open=True)
    else:
        pool = None

    def work(_index):
        if mode == "direct":
            with psycopg.connect(CONNINFO, connect_timeout=3) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT pg_backend_pid()")
                    pid = cur.fetchone()[0]
        else:
            with pool.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT pg_backend_pid()")
                    pid = cur.fetchone()[0]
        completion_ms = (time.perf_counter() - started) * 1000
        with lock:
            completions.append([round(completion_ms, 1), pid])

    with ThreadPoolExecutor(max_workers=CONCURRENCY) as executor:
        list(executor.map(work, range(OPERATIONS)))

    if pool is not None:
        pool.close()

    completions.sort()
    wall_ms = (time.perf_counter() - started) * 1000
    cumulative = []
    seen = set()
    for completion_ms, pid in completions:
        seen.add(pid)
        cumulative.append([completion_ms, len(seen)])

    return {
        "mode": mode,
        "operations": OPERATIONS,
        "concurrency": CONCURRENCY,
        "wall_ms": round(wall_ms, 1),
        "unique_backend_pids": len(seen),
        "cumulative_distinct_backends": cumulative,
    }


def main():
    results = [run("direct"), run("pooled")]
    payload = {
        "experiment": "connection churn, client-side measurement",
        "resource": "postgres",
        "client": "python psycopg3",
        "note": "cumulative distinct backend pids by operation completion time",
        "runs": results,
    }
    out = Path("/app/results/churn-evidence.json")
    if not out.parent.exists():
        out = Path("results/churn-evidence.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    for result in results:
        print(f"{result['mode']}: wall={result['wall_ms']}ms unique_backends={result['unique_backend_pids']}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
