#!/usr/bin/env python3
"""Measured PostgreSQL deadlock lab used by the StackPractices recipe.

The script intentionally creates lock-order deadlocks. Do not point it at a
database you care about; it drops and recreates the lab schema.
"""
from __future__ import annotations

import argparse
import json
import random
import statistics
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import psycopg

DSN = "postgresql://lab:lab@localhost:55432/deadlock_lab"
DEADLOCK = "40P01"


def connect() -> psycopg.Connection:
    return psycopg.connect(DSN, autocommit=False)


def reset_schema() -> None:
    sql = Path(__file__).with_name("schema.sql").read_text(encoding="utf-8")
    with connect() as conn:
        conn.execute(sql)
        conn.commit()


def lock_pair(conn, first: int, second: int) -> None:
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM accounts WHERE id = %s FOR UPDATE", (first,))
        cur.execute("SELECT id FROM accounts WHERE id = %s FOR UPDATE", (second,))


def opposed_round(round_index: int, ordered: bool, barrier: threading.Barrier, results: list[dict]) -> None:
    """Run one synchronized two-transaction round."""
    def worker(worker_index: int) -> None:
        outcome = {"round": round_index, "worker": worker_index, "deadlocks": 0, "committed": False, "elapsed_ms": None}
        started = time.perf_counter()
        try:
            with connect() as conn:
                if ordered:
                    first, second = 1, 2
                else:
                    first, second = (1, 2) if worker_index == 0 else (2, 1)
                with conn.cursor() as cur:
                    if ordered:
                        barrier.wait(timeout=5)
                        cur.execute("SELECT id FROM accounts WHERE id = %s FOR UPDATE", (first,))
                    else:
                        cur.execute("SELECT id FROM accounts WHERE id = %s FOR UPDATE", (first,))
                        barrier.wait(timeout=5)
                    cur.execute("SELECT id FROM accounts WHERE id = %s FOR UPDATE", (second,))
                conn.commit()
                outcome["committed"] = True
        except psycopg.Error as exc:
            if getattr(exc, "sqlstate", None) == DEADLOCK:
                outcome["deadlocks"] = 1
            else:
                outcome["error"] = f"{type(exc).__name__}: {exc}"
        except threading.BrokenBarrierError as exc:
            outcome["error"] = f"broken barrier: {exc}"
        finally:
            outcome["elapsed_ms"] = round((time.perf_counter() - started) * 1000, 2)
            results.append(outcome)

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()


def run_ordering_experiment(rounds: int) -> dict:
    """Measure opposite-order versus ordered locking in synchronized pairs."""
    experiment = {}
    for mode, ordered in [("opposite_order", False), ("ordered", True)]:
        reset_schema()
        results: list[dict] = []
        for round_index in range(rounds):
            barrier = threading.Barrier(2)
            opposed_round(round_index, ordered, barrier, results)
        errors = [r for r in results if "error" in r]
        experiment[mode] = {
            "rounds": rounds,
            "transactions": len(results),
            "deadlock_victims": sum(r["deadlocks"] for r in results),
            "commits": sum(1 for r in results if r["committed"]),
            "rounds_with_deadlock": len({r["round"] for r in results if r["deadlocks"]}),
            "median_transaction_ms": round(statistics.median(r["elapsed_ms"] for r in results), 2),
            "errors": errors[:3],
        }
    return experiment


def retry_transfer(worker_index: int, mode: str, stop_at: float, counts: dict, lock: threading.Lock) -> None:
    rng = random.Random(10_000 + worker_index)
    while time.monotonic() < stop_at:
        first, second = (1, 2) if worker_index % 2 == 0 else (2, 1)
        attempts = 0
        while attempts < 6 and time.monotonic() < stop_at:
            attempts += 1
            try:
                with connect() as conn:
                    lock_pair(conn, first, second)
                    conn.commit()
                with lock:
                    counts["commits"] += 1
                    counts["attempts"] += attempts
                break
            except psycopg.Error as exc:
                if getattr(exc, "sqlstate", None) != DEADLOCK:
                    with lock:
                        counts["other_errors"] += 1
                    break
                with lock:
                    counts["deadlocks"] += 1
                if attempts >= 6:
                    with lock:
                        counts["exhausted"] += 1
                    break
                if mode == "fixed_100ms":
                    time.sleep(0.1)
                elif mode == "full_jitter_100ms":
                    time.sleep(rng.uniform(0, 0.1))


def run_retry_experiment(workers: int, seconds: float) -> dict:
    """Measure collision behavior of fixed-delay versus full-jitter retries."""
    experiment = {}
    for mode in ["fixed_100ms", "full_jitter_100ms"]:
        reset_schema()
        counts = {"commits": 0, "attempts": 0, "deadlocks": 0, "exhausted": 0, "other_errors": 0}
        lock = threading.Lock()
        stop_at = time.monotonic() + seconds
        threads = [threading.Thread(target=retry_transfer, args=(i, mode, stop_at, counts, lock)) for i in range(workers)]
        started = time.perf_counter()
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        elapsed = time.perf_counter() - started
        counts.update({
            "workers": workers,
            "seconds_requested": seconds,
            "elapsed_seconds": round(elapsed, 2),
            "deadlocks_per_commit": round(counts["deadlocks"] / counts["commits"], 3) if counts["commits"] else None,
        })
        experiment[mode] = counts
    return experiment


def run_timeout_probe() -> dict:
    """Show that PostgreSQL lock timeout is 55P03, not deadlock 40P01."""
    reset_schema()
    barrier = threading.Barrier(2)
    probe_result: dict = {}

    def blocker() -> None:
        with connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM accounts WHERE id = 1 FOR UPDATE")
                barrier.wait(timeout=5)
                time.sleep(1.2)
            conn.commit()

    def waiter() -> None:
        barrier.wait(timeout=5)
        started = time.perf_counter()
        try:
            with connect() as conn:
                with conn.cursor() as cur:
                    cur.execute("SET LOCAL lock_timeout = '200ms'")
                    cur.execute("SELECT id FROM accounts WHERE id = 1 FOR UPDATE")
                conn.commit()
                probe_result["committed"] = True
        except psycopg.Error as exc:
            probe_result.update({
                "sqlstate": getattr(exc, "sqlstate", None),
                "error_name": type(exc).__name__,
                "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
                "message_first_line": str(exc).splitlines()[0] if str(exc) else "",
            })

    threads = [threading.Thread(target=blocker), threading.Thread(target=waiter)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return probe_result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rounds", type=int, default=30)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--seconds", type=float, default=4.0)
    parser.add_argument("--output", default="results/postgresql-deadlock-lab.json")
    args = parser.parse_args()

    started = datetime.now(timezone.utc)
    with connect() as conn:
        version = conn.execute("SHOW server_version").fetchone()[0]

    data = {
        "metadata": {
            "generated_at_utc": started.isoformat(),
            "engine": "PostgreSQL",
            "server_version": version,
            "client": "psycopg 3.3.6",
            "rounds_per_ordering_mode": args.rounds,
            "retry_workers": args.workers,
            "retry_seconds_per_mode": args.seconds,
            "note": "Thread scheduling is nondeterministic; rerun to sample the distribution, not to reproduce bit-identical counts.",
        },
        "ordering_experiment": run_ordering_experiment(args.rounds),
        "retry_experiment": run_retry_experiment(args.workers, args.seconds),
        "lock_timeout_probe": run_timeout_probe(),
    }

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    print("PostgreSQL deadlock lab")
    print(f"server_version={version} generated_at={data['metadata']['generated_at_utc']}")
    print("ordering:")
    for mode, row in data["ordering_experiment"].items():
        print(f"  {mode}: {row['rounds_with_deadlock']}/{row['rounds']} rounds with deadlock, {row['commits']}/{row['transactions']} commits")
    print("retry collision experiment:")
    for mode, row in data["retry_experiment"].items():
        print(f"  {mode}: {row['deadlocks']} deadlocks, {row['commits']} commits, deadlocks/commit={row['deadlocks_per_commit']}")
    timeout = data["lock_timeout_probe"]
    print(f"lock timeout probe: sqlstate={timeout.get('sqlstate')} elapsed_ms={timeout.get('elapsed_ms')}")


if __name__ == "__main__":
    main()
