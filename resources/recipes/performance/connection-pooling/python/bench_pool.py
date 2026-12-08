"""Measure direct connection setup versus pooled reuse against the local lab services."""
import argparse
import concurrent.futures
import json
import os
import statistics
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import mysql.connector
import mysql.connector.pooling
import psycopg
import psycopg_pool
import redis
import requests
from requests.adapters import HTTPAdapter

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "results" / "benchmark-results.jsonl"

PG_CONNINFO = (
    f"host={os.getenv('PGHOST', '127.0.0.1')} "
    f"port={os.getenv('PGPORT', '55432')} "
    f"dbname={os.getenv('PGDATABASE', 'bench')} "
    f"user={os.getenv('PGUSER', 'bench')} "
    f"password={os.getenv('PGPASSWORD', 'bench')}"
)
PG_BENCH_CONNINFO = PG_CONNINFO + " application_name=pool_bench"
MYSQL_CONFIG = {
    "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
    "port": int(os.getenv("MYSQL_PORT", "33306")),
    "database": os.getenv("MYSQL_DATABASE", "bench"),
    "user": os.getenv("MYSQL_USER", "bench"),
    "password": os.getenv("MYSQL_PASSWORD", "bench"),
    "autocommit": True,
}
REDIS_HOST = os.getenv("REDIS_HOST", "127.0.0.1")
REDIS_PORT = int(os.getenv("REDIS_PORT", "56379"))
HTTP_BASE_URL = os.getenv("HTTP_BASE_URL", "http://127.0.0.1:18080")


def percentile(values, pct):
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round((pct / 100) * (len(ordered) - 1))))
    return ordered[index]


def run_parallel(work, operations, concurrency):
    latencies = []
    connection_ids = []
    errors = []
    started = time.perf_counter()
    with concurrent.futures.ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [executor.submit(work, index) for index in range(operations)]
        for future in concurrent.futures.as_completed(futures):
            try:
                elapsed_ms, connection_id = future.result()
                latencies.append(elapsed_ms)
                connection_ids.append(connection_id)
            except Exception as exc:  # the summary needs real failure counts, not a crash
                errors.append(f"{type(exc).__name__}: {exc}")
    wall_ms = (time.perf_counter() - started) * 1000
    return latencies, connection_ids, errors, wall_ms


def sample_postgres_connections(stop_event, samples, reference_started):
    # The sampler connects without the pool_bench application_name, so the
    # filtered count never includes its own probe connection.
    try:
        seen_pids = set()
        with psycopg.connect(PG_CONNINFO, connect_timeout=3) as conn:
            while not stop_event.is_set():
                with conn.cursor() as cur:
                    cur.execute(
                        "SELECT pid FROM pg_stat_activity "
                        "WHERE datname = 'bench' AND application_name = 'pool_bench'"
                    )
                    pids = {row[0] for row in cur.fetchall()}
                    seen_pids.update(pids)
                    elapsed_ms = (time.perf_counter() - reference_started) * 1000
                    samples.append([round(elapsed_ms, 1), len(pids), len(seen_pids)])
                time.sleep(0.005)
    except Exception:
        pass


def postgres_operation_factory(mode, pool):
    def work(_index):
        started = time.perf_counter()
        if mode == "direct":
            with psycopg.connect(PG_BENCH_CONNINFO, connect_timeout=3) as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT pg_backend_pid()")
                    connection_id = cur.fetchone()[0]
        else:
            with pool.connection() as conn:
                with conn.cursor() as cur:
                    cur.execute("SELECT pg_backend_pid()")
                    connection_id = cur.fetchone()[0]
        return (time.perf_counter() - started) * 1000, connection_id

    return work


def mysql_operation_factory(mode, pool):
    def work(_index):
        started = time.perf_counter()
        if mode == "direct":
            conn = mysql.connector.connect(**MYSQL_CONFIG)
        else:
            conn = pool.get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT CONNECTION_ID()")
            connection_id = cursor.fetchone()[0]
            cursor.close()
        finally:
            conn.close()
        return (time.perf_counter() - started) * 1000, connection_id

    return work


def redis_operation_factory(mode, client):
    def work(_index):
        started = time.perf_counter()
        if mode == "direct":
            local = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, socket_timeout=3)
            try:
                connection_id = local.execute_command("CLIENT ID")
            finally:
                local.close()
        else:
            connection_id = client.execute_command("CLIENT ID")
        return (time.perf_counter() - started) * 1000, connection_id

    return work


def http_stats():
    response = requests.get(f"{HTTP_BASE_URL}/stats", timeout=3)
    response.raise_for_status()
    return response.json()


def http_operation_factory(mode, session):
    headers = {"Connection": "close"} if mode == "direct" else {}

    def work(_index):
        started = time.perf_counter()
        if mode == "direct":
            response = requests.get(f"{HTTP_BASE_URL}/fast", headers=headers, timeout=3)
        else:
            response = session.get(f"{HTTP_BASE_URL}/fast", timeout=3)
        response.raise_for_status()
        connection_id = response.json()["connection_id"]
        return (time.perf_counter() - started) * 1000, connection_id

    return work


def redis_info_counter():
    client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, socket_timeout=3)
    try:
        return int(client.info().get("total_connections_received", 0))
    finally:
        client.close()


def benchmark(resource, mode, operations, concurrency, pool_size, warmup):
    pool = None
    session = None
    client = None
    sampler = None
    stop_event = threading.Event()
    samples = []
    server_before = None

    if resource == "postgres":
        if mode == "pooled":
            pool = psycopg_pool.ConnectionPool(
                PG_BENCH_CONNINFO,
                min_size=pool_size,
                max_size=pool_size,
                timeout=5,
                open=True,
            )
        work = postgres_operation_factory(mode, pool)
    elif resource == "mysql":
        if mode == "pooled":
            pool = mysql.connector.pooling.MySQLConnectionPool(
                pool_name="bench_pool",
                pool_size=pool_size,
                pool_reset_session=True,
                **MYSQL_CONFIG,
            )
        work = mysql_operation_factory(mode, pool)
    elif resource == "redis":
        if mode == "pooled":
            redis_pool = redis.ConnectionPool(
                host=REDIS_HOST,
                port=REDIS_PORT,
                max_connections=pool_size,
                socket_timeout=3,
            )
            client = redis.Redis(connection_pool=redis_pool)
        server_before = redis_info_counter()
        work = redis_operation_factory(mode, client)
    elif resource == "http":
        if mode == "pooled":
            session = requests.Session()
            adapter = HTTPAdapter(pool_connections=1, pool_maxsize=pool_size, pool_block=True)
            session.mount("http://", adapter)
            session.mount("https://", adapter)
        server_before = http_stats()["total_connections"]
        work = http_operation_factory(mode, session)
    else:
        raise ValueError(f"unsupported resource: {resource}")

    warmup_operations = min(warmup, operations)
    if warmup_operations:
        run_parallel(work, warmup_operations, concurrency)

    if resource == "postgres":
        reference_started = time.perf_counter()
        sampler = threading.Thread(
            target=sample_postgres_connections,
            args=(stop_event, samples, reference_started),
            daemon=True,
        )
        sampler.start()

    latencies, connection_ids, errors, wall_ms = run_parallel(work, operations, concurrency)

    stop_event.set()
    if sampler:
        sampler.join(timeout=1)
    server_after = None
    if resource == "redis":
        server_after = redis_info_counter()
    elif resource == "http":
        server_after = http_stats()["total_connections"]

    if pool and hasattr(pool, "close"):
        pool.close()
    if session:
        session.close()
    if client:
        client.close()

    successful = len(latencies)
    result = {
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "client": "python",
        "resource": resource,
        "mode": mode,
        "operations": operations,
        "successful_operations": successful,
        "concurrency": concurrency,
        "pool_size": pool_size if mode == "pooled" else None,
        "warmup_operations": warmup_operations,
        "wall_ms": round(wall_ms, 2),
        "throughput_ops_per_sec": round((successful / wall_ms) * 1000, 2) if wall_ms else 0,
        "mean_ms": round(statistics.mean(latencies), 3) if latencies else None,
        "p50_ms": round(percentile(latencies, 50), 3) if latencies else None,
        "p95_ms": round(percentile(latencies, 95), 3) if latencies else None,
        "errors": len(errors),
        "error_samples": errors[:3],
        "unique_connection_ids": len(set(connection_ids)),
    }

    if resource == "postgres":
        counts = [row[1] for row in samples]
        result["server_connection_samples"] = len(samples)
        result["server_peak_connections"] = max(counts) if counts else None
        result["server_connection_timeline"] = samples
    elif resource in {"redis", "http"}:
        # The two stats probes also open HTTP connections; subtract them for HTTP.
        adjustment = 2 if resource == "http" else 0
        result["server_connections_created"] = max(0, (server_after or 0) - (server_before or 0) - adjustment)

    return result


def append_result(path, result):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(result, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--resource", choices=["postgres", "mysql", "redis", "http"], required=True)
    parser.add_argument("--mode", choices=["direct", "pooled"], required=True)
    parser.add_argument("--operations", type=int, default=240)
    parser.add_argument("--concurrency", type=int, default=12)
    parser.add_argument("--pool-size", type=int, default=None)
    parser.add_argument("--warmup", type=int, default=24)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    pool_size = args.pool_size or args.concurrency
    result = benchmark(args.resource, args.mode, args.operations, args.concurrency, pool_size, args.warmup)
    append_result(args.output, result)
    print(
        f"python {args.resource:8s} {args.mode:6s} "
        f"mean={result['mean_ms']}ms p95={result['p95_ms']}ms "
        f"throughput={result['throughput_ops_per_sec']}ops/s "
        f"unique_connections={result['unique_connection_ids']} errors={result['errors']}"
    )


if __name__ == "__main__":
    main()
