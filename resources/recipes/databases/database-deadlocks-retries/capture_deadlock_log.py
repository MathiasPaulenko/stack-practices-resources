#!/usr/bin/env python3
"""Capture a real PostgreSQL deadlock log excerpt from the disposable lab."""
from __future__ import annotations

import argparse
import shutil
import subprocess
import threading
import time
from pathlib import Path

import psycopg

DSN = "postgresql://lab:lab@localhost:55432/deadlock_lab"
CONTAINER = "deadlock-lab-postgres"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dsn", default=DSN)
    parser.add_argument("--container", default=CONTAINER)
    parser.add_argument("--output", default="results/postgresql-deadlock-log-excerpt.txt")
    return parser.parse_args()


def connect(dsn: str, *, autocommit: bool = False) -> psycopg.Connection:
    return psycopg.connect(dsn, autocommit=autocommit)


def enable_lock_wait_logging(dsn: str) -> None:
    with connect(dsn, autocommit=True) as conn:
        conn.execute("ALTER SYSTEM SET log_lock_waits = on")
        conn.execute("SELECT pg_reload_conf()")
    time.sleep(0.2)


def reset_schema(dsn: str) -> None:
    sql = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with connect(dsn) as conn:
        conn.execute(sql)
        conn.commit()


def trigger_deadlock(dsn: str) -> None:
    barrier = threading.Barrier(2)

    def worker(first: int, second: int) -> None:
        with connect(dsn) as conn:
            try:
                with conn.cursor() as cur:
                    cur.execute("SELECT id FROM accounts WHERE id = %s FOR UPDATE", (first,))
                    barrier.wait(timeout=5)
                    cur.execute("SELECT id FROM accounts WHERE id = %s FOR UPDATE", (second,))
                conn.commit()
            except psycopg.Error:
                conn.rollback()

    threads = [
        threading.Thread(target=worker, args=(1, 2)),
        threading.Thread(target=worker, args=(2, 1)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


def capture_container_log(container: str, output_path: Path) -> int:
    if not shutil.which("docker"):
        raise RuntimeError("docker CLI is required to capture the container log")
    result = subprocess.run(
        ["docker", "logs", "--since", "10m", container],
        check=True,
        capture_output=True,
        text=True,
    )
    lines = (result.stdout + result.stderr).splitlines()
    matches = [i for i, line in enumerate(lines) if "detected deadlock while waiting" in line]
    start = matches[-1] if matches else None
    if start is None:
        raise RuntimeError("no deadlock log entry found; check that log_lock_waits reloaded")
    excerpt = "\n".join(lines[start : start + 19]) + "\n"
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(excerpt, encoding="utf-8")
    return len(excerpt.splitlines())


def main() -> None:
    args = parse_args()
    enable_lock_wait_logging(args.dsn)
    reset_schema(args.dsn)
    trigger_deadlock(args.dsn)
    time.sleep(1)
    count = capture_container_log(args.container, Path(args.output))
    print(f"captured {count} PostgreSQL deadlock log lines in {args.output}")


if __name__ == "__main__":
    main()
