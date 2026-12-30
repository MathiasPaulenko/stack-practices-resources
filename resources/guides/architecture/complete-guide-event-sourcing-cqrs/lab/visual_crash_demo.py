"""Run the projection-crash experiment with camera-readable progressive output."""
from __future__ import annotations

import argparse
import time
from typing import Any, Callable

import psycopg

from .projection import (
    apply_batch_without_checkpoint,
    checkpoint,
    process_projection_batch,
    processed_count,
    read_balance,
    reset_projection_state,
    seed_crash_events,
)

POSTGRES_DSN = "host=localhost port=55432 dbname=es_cqrs_lab user=lab password=lab"

Emit = Callable[[str], None]


def money(cents: int) -> str:
    sign = "-" if cents < 0 else ""
    return f"{sign}${abs(cents) / 100:.2f}"


def oracle_failures(naive: dict[str, Any], idempotent: dict[str, Any]) -> list[str]:
    expected = {
        "naive": {
            "beforeRestart": (16500, 6),
            "restartApplied": 3,
            "afterRestart": (24500, 9),
            "checkpoint": 6,
        },
        "idempotent": {
            "beforeRestart": (16500, 6),
            "restartApplied": 0,
            "afterRestart": (16500, 6),
            "checkpoint": 6,
        },
    }
    failures: list[str] = []
    for mode, outcome in [("naive", naive), ("idempotent", idempotent)]:
        for key, wanted in expected[mode].items():
            actual = outcome.get(key)
            if isinstance(actual, list):
                actual = tuple(actual)
            if actual != wanted:
                failures.append(f"{mode} {key}: expected {wanted!r}, got {actual!r}")
    return failures


def beat(message: str, delay: float, emit: Emit) -> None:
    emit(message)
    if delay > 0:
        time.sleep(delay)


def run_visual_mode(conn: psycopg.Connection, mode: str, delay: float, emit: Emit) -> dict[str, Any]:
    reset_projection_state(conn)
    beat(f"[{mode}] state reset · checkpoint 0", delay, emit)

    seed_crash_events(conn)
    beat(f"[{mode}] seeded 6 events · target balance {money(16500)}", delay, emit)

    first_seen, first_applied = process_projection_batch(conn, batch_size=3, mode=mode)
    first_balance = read_balance(conn, "acct-crash")
    first_checkpoint = checkpoint(conn)
    beat(
        f"[{mode}] batch 1 applied {first_applied}/{first_seen} · checkpoint {first_checkpoint} · balance {money(first_balance[0])}",
        delay,
        emit,
    )

    crashed_positions = apply_batch_without_checkpoint(conn, batch_size=3, mode=mode)
    before_restart = read_balance(conn, "acct-crash")
    crashed_checkpoint = checkpoint(conn)
    position_list = ", ".join(str(position) for position in crashed_positions)
    beat(
        f"[{mode}] crash: positions {position_list} committed · checkpoint still {crashed_checkpoint}",
        delay,
        emit,
    )
    beat(
        f"[{mode}] before restart: balance {money(before_restart[0])} · {before_restart[1]} applications",
        delay,
        emit,
    )

    restart_seen, restart_applied = process_projection_batch(conn, batch_size=3, mode=mode)
    after_restart = read_balance(conn, "acct-crash")
    final_checkpoint = checkpoint(conn)
    beat(
        f"[{mode}] restart reread {restart_seen} events · applied {restart_applied} · checkpoint {final_checkpoint}",
        delay,
        emit,
    )
    beat(
        f"[{mode}] after restart: balance {money(after_restart[0])} · {after_restart[1]} applications",
        delay,
        emit,
    )

    return {
        "mode": mode,
        "firstSeen": first_seen,
        "firstApplied": first_applied,
        "crashedPositions": crashed_positions,
        "beforeRestart": before_restart,
        "restartSeen": restart_seen,
        "restartApplied": restart_applied,
        "afterRestart": after_restart,
        "checkpoint": final_checkpoint,
        "processedRows": processed_count(conn),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--delay", type=float, default=0.55, help="seconds to hold each output beat")
    args = parser.parse_args()

    def emit(message: str) -> None:
        print(message, flush=True)

    emit("event-sourcing projection crash lab · PostgreSQL read model")
    emit("workload: +$100.00, -$40.00, +$25.00 | +$30.00, -$10.00, +$60.00")
    time.sleep(min(args.delay, 0.8))

    conn = psycopg.connect(POSTGRES_DSN, autocommit=True)
    try:
        naive = run_visual_mode(conn, "naive", args.delay, emit)
        emit("")
        idempotent = run_visual_mode(conn, "idempotent", args.delay, emit)
    finally:
        conn.close()

    failures = oracle_failures(naive, idempotent)
    if failures:
        for failure in failures:
            emit(f"[oracle] FAIL {failure}")
        return 1

    emit("")
    emit("[oracle] PASS naive replay duplicated $80.00; idempotent replay applied 0")
    time.sleep(min(args.delay * 2, 1.2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
