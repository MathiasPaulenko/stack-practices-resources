"""Reproduce pool exhaustion and HTTP pool-blocking behavior against the local lab."""
import argparse
import concurrent.futures
import os
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import mysql.connector
import mysql.connector.pooling
import psycopg_pool
import redis
import requests
from requests.adapters import HTTPAdapter

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "results" / "python-exhaustion.txt"
PG_CONNINFO = (
    f"host={os.getenv('PGHOST', '127.0.0.1')} "
    f"port={os.getenv('PGPORT', '55432')} "
    f"dbname={os.getenv('PGDATABASE', 'bench')} "
    f"user={os.getenv('PGUSER', 'bench')} "
    f"password={os.getenv('PGPASSWORD', 'bench')}"
)
MYSQL_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.getenv("MYSQL_PORT", "33306")),
    "database": "bench",
    "user": "bench",
    "password": "bench",
    "autocommit": True,
}
HTTP_BASE_URL = os.getenv("HTTP_BASE_URL", "http://127.0.0.1:18080")


def parallel(task, count):
    with concurrent.futures.ThreadPoolExecutor(max_workers=count) as executor:
        return list(executor.map(task, range(count)))


def demo_postgres_timeout():
    pool = psycopg_pool.ConnectionPool(PG_CONNINFO, min_size=2, max_size=2, timeout=0.4, open=True)

    def task(_):
        started = time.perf_counter()
        try:
            with pool.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT pg_backend_pid(), pg_sleep(1.2)")
                    row = cur.fetchone()
            return {"ok": True, "ms": (time.perf_counter() - started) * 1000, "connection_id": row[0]}
        except Exception as exc:
            return {"ok": False, "ms": (time.perf_counter() - started) * 1000, "error": type(exc).__name__, "detail": str(exc)}

    rows = parallel(task, 6)
    pool.close()
    return {
        "scenario": "postgres psycopg_pool max_size=2 timeout=0.4s concurrency=6",
        "successes": sum(1 for row in rows if row["ok"]),
        "errors": sum(1 for row in rows if not row["ok"]),
        "error_types": sorted({row.get("error", "ok") for row in rows if not row["ok"]}),
        "max_ms": round(max(row["ms"] for row in rows), 1),
        "rows": rows,
    }


def demo_postgres_leak():
    pool = psycopg_pool.ConnectionPool(PG_CONNINFO, min_size=0, max_size=2, timeout=0.4, open=True)
    leaked = [pool.getconn(), pool.getconn()]
    try:
        pool.getconn()
        leak_error = "no error"
    except Exception as exc:
        leak_error = f"{type(exc).__name__}: {exc}"
    for conn in leaked:
        pool.putconn(conn)
    with pool.connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
    pool.close()
    return {
        "scenario": "postgres two borrowed connections never returned",
        "third_checkout": leak_error,
        "after_returning": "checkout succeeds again",
    }


def demo_mysql_timeout():
    pool = mysql.connector.pooling.MySQLConnectionPool(
        pool_name="tiny_mysql_pool",
        pool_size=2,
        **MYSQL_CONFIG,
    )
    first = pool.get_connection()
    second = pool.get_connection()
    try:
        pool.get_connection()
        third_error = "no error"
    except Exception as exc:
        third_error = f"{type(exc).__name__}: {exc}"
    first.close()
    replacement = pool.get_connection()
    replacement.close()
    second.close()
    return {
        "scenario": "mysql connector pool_size=2 with both connections checked out",
        "third_checkout": third_error,
        "after_returning": "checkout succeeds again",
    }


def demo_redis_timeout():
    blocking_pool = redis.BlockingConnectionPool(
        host=os.getenv("REDIS_HOST", "127.0.0.1"),
        port=int(os.getenv("REDIS_PORT", "56379")),
        max_connections=2,
        timeout=0.5,
        socket_timeout=3,
    )
    client = redis.Redis(connection_pool=blocking_pool)

    def task(_):
        started = time.perf_counter()
        try:
            client.blpop("missing-key", timeout=2)
            return {"ok": True, "ms": (time.perf_counter() - started) * 1000}
        except Exception as exc:
            return {"ok": False, "ms": (time.perf_counter() - started) * 1000, "error": type(exc).__name__, "detail": str(exc)}

    rows = parallel(task, 6)
    client.close()
    return {
        "scenario": "redis-py BlockingConnectionPool max_connections=2 timeout=0.5s concurrency=6 with BLPOP",
        "successes": sum(1 for row in rows if row["ok"]),
        "errors": sum(1 for row in rows if not row["ok"]),
        "error_types": sorted({row.get("error", "ok") for row in rows if not row["ok"]}),
        "max_ms": round(max(row["ms"] for row in rows), 1),
        "rows": rows,
    }


def demo_http_block(block):
    session = requests.Session()
    adapter = HTTPAdapter(pool_connections=1, pool_maxsize=2, pool_block=block)
    session.mount("http://", adapter)
    reference_started = time.perf_counter()

    def task(index):
        request_started = time.perf_counter()
        response = session.get(f"{HTTP_BASE_URL}/slow?ms=1200", timeout=8)
        response.raise_for_status()
        request_finished = time.perf_counter()
        return {
            "index": index,
            "start_ms": round((request_started - reference_started) * 1000, 1),
            "end_ms": round((request_finished - reference_started) * 1000, 1),
            "ms": (request_finished - request_started) * 1000,
            "connection_id": response.json()["connection_id"],
        }

    rows = parallel(task, 6)
    wall_ms = (time.perf_counter() - reference_started) * 1000
    session.close()
    return {
        "scenario": f"urllib3 HTTPAdapter pool_maxsize=2 pool_block={str(block).lower()} concurrency=6",
        "unique_connection_ids": len({row["connection_id"] for row in rows}),
        "connection_ids": sorted({row["connection_id"] for row in rows}),
        "wall_ms": round(wall_ms, 1),
        "max_request_ms": round(max(row["ms"] for row in rows), 1),
        "requests": sorted(rows, key=lambda row: row["index"]),
    }


def render(results):
    lines = [
        f"python exhaustion demo · {datetime.now(timezone.utc).date().isoformat()}",
        "services: postgres:16.11, mysql:8.4.7, redis:8.2.2, local HTTP target",
        "",
    ]
    for item in results:
        lines.append(f"$ {item['scenario']}")
        for key, value in item.items():
            if key not in {"scenario", "rows", "requests"}:
                lines.append(f"  {key}: {value}")
        lines.append("")
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    results = [
        demo_postgres_timeout(),
        demo_postgres_leak(),
        demo_mysql_timeout(),
        demo_redis_timeout(),
        demo_http_block(True),
        demo_http_block(False),
    ]
    text = render(results)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(text, encoding="utf-8")
    (args.output.parent / "python-exhaustion.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
