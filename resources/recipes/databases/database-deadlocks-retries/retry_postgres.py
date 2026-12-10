#!/usr/bin/env python3
"""Production-shaped PostgreSQL retry wrapper for complete transactions."""
from __future__ import annotations

import random
import time

import psycopg

RETRYABLE_SQLSTATES = {"40P01", "40001"}  # deadlock_detected, serialization_failure


def run_with_deadlock_retry(operation, max_attempts: int = 4):
    """Run a complete database transaction with bounded full-jitter backoff."""
    for attempt in range(max_attempts):
        try:
            return operation()
        except psycopg.Error as exc:
            if getattr(exc, "sqlstate", None) not in RETRYABLE_SQLSTATES:
                raise
            if attempt == max_attempts - 1:
                raise
            ceiling = min(0.5, 0.025 * (2 ** attempt))
            time.sleep(random.uniform(0, ceiling))


def transfer(conn, operation_id: str, from_id: int, to_id: int, amount) -> None:
    """Transfer money once, recording the business operation atomically."""
    ids = sorted((from_id, to_id))
    with conn.cursor() as cur:
        cur.execute(
            "SELECT id FROM accounts WHERE id = ANY(%s) ORDER BY id FOR UPDATE",
            (ids,),
        )
        cur.execute(
            """INSERT INTO transfer_log (operation_id, from_id, to_id, amount)
               VALUES (%s, %s, %s, %s)
               ON CONFLICT (operation_id) DO NOTHING
               RETURNING operation_id""",
            (operation_id, from_id, to_id, amount),
        )
        if cur.fetchone() is None:
            return  # duplicate delivery: the first committed result stands
        cur.execute("UPDATE accounts SET balance = balance - %s WHERE id = %s", (amount, from_id))
        cur.execute("UPDATE accounts SET balance = balance + %s WHERE id = %s", (amount, to_id))


def transfer_once(dsn: str, operation_id: str, from_id: int, to_id: int, amount) -> None:
    def unit_of_work():
        with psycopg.connect(dsn) as conn:
            transfer(conn, operation_id, from_id, to_id, amount)
            conn.commit()
    return run_with_deadlock_retry(unit_of_work)
