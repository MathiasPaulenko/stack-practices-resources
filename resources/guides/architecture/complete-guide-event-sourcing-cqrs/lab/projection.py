"""Read-model projection harness used for crash, lag, and rebuild measurements."""
from __future__ import annotations

import json
import uuid
from typing import Any

import psycopg

from .workload import deterministic_uuid

PROJECTION_NAME = "account_balance"


def projection_rows(total_events: int, accounts: int = 32) -> list[tuple[Any, ...]]:
    rows: list[tuple[Any, ...]] = []
    sequences = {f"acct-{index:02d}": 0 for index in range(accounts)}
    for index in range(total_events):
        account_id = f"acct-{index % accounts:02d}"
        sequence = sequences[account_id]
        sequences[account_id] += 1
        amount = ((index * 53 + len(account_id) * 17) % 241) - 120
        if amount == 0:
            amount = 37
        event_type = "AccountCredited" if amount > 0 else "AccountDebited"
        data = {
            "accountId": account_id,
            "amountCents": amount,
            "currency": "USD",
            "sequence": sequence,
        }
        rows.append(
            (
                str(deterministic_uuid("projection", total_events, index)),
                account_id,
                sequence,
                event_type,
                amount,
                json.dumps(data, separators=(",", ":"), sort_keys=True),
            )
        )
    return rows


def insert_projection_rows(conn: psycopg.Connection, rows: list[tuple[Any, ...]]) -> None:
    with conn.transaction():
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO projection_events
                    (event_id, account_id, account_sequence, event_type, amount_cents, data)
                VALUES (%s, %s, %s, %s, %s, %s::jsonb)
                """,
                rows,
            )


def reset_projection_events(conn: psycopg.Connection) -> None:
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("TRUNCATE projection_events RESTART IDENTITY")


def reset_projection_state(conn: psycopg.Connection) -> None:
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("TRUNCATE projection_checkpoint, account_read_model, processed_events")


def seed_projection_events(conn: psycopg.Connection, total_events: int, accounts: int = 32) -> None:
    reset_projection_events(conn)
    rows = projection_rows(total_events, accounts)
    for start in range(0, len(rows), 500):
        insert_projection_rows(conn, rows[start : start + 500])


def crash_rows() -> list[tuple[Any, ...]]:
    amounts = [10000, -4000, 2500, 3000, -1000, 6000]
    rows: list[tuple[Any, ...]] = []
    for sequence, amount in enumerate(amounts):
        event_type = "AccountCredited" if amount > 0 else "AccountDebited"
        data = {
            "accountId": "acct-crash",
            "amountCents": amount,
            "currency": "USD",
            "sequence": sequence,
        }
        rows.append(
            (
                str(deterministic_uuid("projection-crash", sequence)),
                "acct-crash",
                sequence,
                event_type,
                amount,
                json.dumps(data, separators=(",", ":"), sort_keys=True),
            )
        )
    return rows


def seed_crash_events(conn: psycopg.Connection) -> None:
    reset_projection_events(conn)
    insert_projection_rows(conn, crash_rows())


def checkpoint(conn: psycopg.Connection, projection_name: str = PROJECTION_NAME) -> int:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT COALESCE((SELECT position FROM projection_checkpoint WHERE projection_name = %s), 0)",
            (projection_name,),
        )
        return int(cur.fetchone()[0])


def max_projection_position(conn: psycopg.Connection) -> int:
    with conn.cursor() as cur:
        cur.execute("SELECT COALESCE(MAX(global_position), 0) FROM projection_events")
        return int(cur.fetchone()[0])


def _fetch_batch(
    cur: psycopg.Cursor,
    projection_name: str,
    batch_size: int,
    max_position: int | None = None,
) -> tuple[int, list[tuple[Any, ...]]]:
    cur.execute(
        "SELECT COALESCE((SELECT position FROM projection_checkpoint WHERE projection_name = %s), 0)",
        (projection_name,),
    )
    current_position = int(cur.fetchone()[0])
    if max_position is None:
        cur.execute(
            """
            SELECT global_position, event_id, account_id, amount_cents
            FROM projection_events
            WHERE global_position > %s
            ORDER BY global_position
            LIMIT %s
            """,
            (current_position, batch_size),
        )
    else:
        cur.execute(
            """
            SELECT global_position, event_id, account_id, amount_cents
            FROM projection_events
            WHERE global_position > %s AND global_position <= %s
            ORDER BY global_position
            LIMIT %s
            """,
            (current_position, max_position, batch_size),
        )
    return current_position, list(cur.fetchall())


def _apply_row(cur: psycopg.Cursor, row: tuple[Any, ...], mode: str) -> bool:
    position, event_id, account_id, amount = int(row[0]), str(row[1]), str(row[2]), int(row[3])
    should_apply = True
    if mode == "idempotent":
        cur.execute(
            """
            INSERT INTO processed_events (projection_name, event_id)
            VALUES (%s, %s)
            ON CONFLICT DO NOTHING
            RETURNING event_id
            """,
            (PROJECTION_NAME, event_id),
        )
        should_apply = cur.fetchone() is not None
    if should_apply:
        cur.execute(
            """
            INSERT INTO account_read_model
                (account_id, balance_cents, event_count, last_event_position)
            VALUES (%s, %s, 1, %s)
            ON CONFLICT (account_id) DO UPDATE SET
                balance_cents = account_read_model.balance_cents + EXCLUDED.balance_cents,
                event_count = account_read_model.event_count + 1,
                last_event_position = GREATEST(
                    account_read_model.last_event_position,
                    EXCLUDED.last_event_position
                )
            """,
            (account_id, amount, position),
        )
    return should_apply


def process_projection_batch(
    conn: psycopg.Connection,
    batch_size: int = 250,
    mode: str = "idempotent",
    projection_name: str = PROJECTION_NAME,
    max_position: int | None = None,
) -> tuple[int, int]:
    """Process one batch and atomically advance the checkpoint. Returns (seen, applied)."""
    with conn.transaction():
        with conn.cursor() as cur:
            _, rows = _fetch_batch(cur, projection_name, batch_size, max_position)
            applied = sum(1 for row in rows if _apply_row(cur, row, mode))
            if rows:
                cur.execute(
                    """
                    INSERT INTO projection_checkpoint (projection_name, position)
                    VALUES (%s, %s)
                    ON CONFLICT (projection_name) DO UPDATE SET position = EXCLUDED.position
                    """,
                    (projection_name, int(rows[-1][0])),
                )
            return len(rows), applied


def apply_batch_without_checkpoint(
    conn: psycopg.Connection,
    batch_size: int,
    mode: str,
    projection_name: str = PROJECTION_NAME,
) -> list[int]:
    """Apply a batch but omit the checkpoint write, simulating a crash between both writes."""
    with conn.transaction():
        with conn.cursor() as cur:
            _, rows = _fetch_batch(cur, projection_name, batch_size)
            for row in rows:
                _apply_row(cur, row, mode)
            return [int(row[0]) for row in rows]


def read_balance(conn: psycopg.Connection, account_id: str) -> tuple[int, int] | None:
    with conn.cursor() as cur:
        cur.execute(
            "SELECT balance_cents, event_count FROM account_read_model WHERE account_id = %s",
            (account_id,),
        )
        row = cur.fetchone()
    if row is None:
        return None
    return int(row[0]), int(row[1])


def processed_count(conn: psycopg.Connection) -> int:
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM processed_events WHERE projection_name = %s", (PROJECTION_NAME,))
        return int(cur.fetchone()[0])


def run_crash_experiment(conn: psycopg.Connection, mode: str) -> dict[str, Any]:
    reset_projection_state(conn)
    seed_crash_events(conn)
    first_seen, first_applied = process_projection_batch(conn, batch_size=3, mode=mode)
    crashed_positions = apply_batch_without_checkpoint(conn, batch_size=3, mode=mode)
    before_restart = read_balance(conn, "acct-crash")
    restart_seen, restart_applied = process_projection_batch(conn, batch_size=3, mode=mode)
    after_restart = read_balance(conn, "acct-crash")
    return {
        "mode": mode,
        "firstSeen": first_seen,
        "firstApplied": first_applied,
        "crashedPositions": crashed_positions,
        "beforeRestart": before_restart,
        "restartSeen": restart_seen,
        "restartApplied": restart_applied,
        "afterRestart": after_restart,
        "checkpoint": checkpoint(conn),
        "processedRows": processed_count(conn),
    }


def rebuild_projection(
    conn: psycopg.Connection,
    total_events: int,
    batch_size: int = 250,
) -> tuple[int, int]:
    reset_projection_state(conn)
    seen = 0
    applied = 0
    while True:
        batch_seen, batch_applied = process_projection_batch(
            conn,
            batch_size=batch_size,
            mode="idempotent",
            max_position=total_events,
        )
        seen += batch_seen
        applied += batch_applied
        if batch_seen == 0 or seen >= total_events:
            break
    return seen, applied
