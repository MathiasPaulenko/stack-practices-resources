"""Batched purge job for expired soft-delete tombstones.

Deletes child rows completely before parent rows, commits every batch, and can
be rerun safely after interruption. Intended for the disposable compose lab,
but the query shape is the production pattern.
"""
from __future__ import annotations

import argparse
import os
from datetime import datetime, timedelta, UTC

import psycopg

TABLES_IN_DELETE_ORDER = ("posts", "users")


def batch_delete(conn, table: str, cutoff: datetime, batch_size: int) -> int:
    if table not in TABLES_IN_DELETE_ORDER:
        raise ValueError(f"unapproved table for purge: {table}")

    with conn.cursor() as cur:
        if table == "posts":
            # A purged parent cannot leave child rows behind, even when the child
            # tombstone is newer or the cascade that created it was missed.
            cur.execute(
                """
                DELETE FROM posts
                 WHERE id IN (
                       SELECT p.id
                         FROM posts p
                         JOIN users u ON u.id = p.user_id
                        WHERE (p.deleted_at IS NOT NULL AND p.deleted_at < %s)
                           OR (u.deleted_at IS NOT NULL AND u.deleted_at < %s)
                        ORDER BY p.deleted_at NULLS LAST, p.id
                        LIMIT %s
                 )
                """,
                (cutoff, cutoff, batch_size),
            )
        else:
            cur.execute(
                """
                DELETE FROM users
                 WHERE id IN (
                       SELECT id
                         FROM users
                        WHERE deleted_at IS NOT NULL
                          AND deleted_at < %s
                        ORDER BY deleted_at, id
                        LIMIT %s
                 )
                """,
                (cutoff, batch_size),
            )
        return cur.rowcount


def tombstone_stats(conn) -> tuple[int, datetime | None]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                (SELECT count(*) FROM posts WHERE deleted_at IS NOT NULL)
              + (SELECT count(*) FROM users WHERE deleted_at IS NOT NULL) AS backlog,
                LEAST(
                    (SELECT min(deleted_at) FROM posts WHERE deleted_at IS NOT NULL),
                    (SELECT min(deleted_at) FROM users WHERE deleted_at IS NOT NULL)
                ) AS oldest
            """
        )
        backlog, oldest = cur.fetchone()
        return backlog, oldest


def purge_table(conn, table: str, cutoff: datetime, batch_size: int) -> int:
    total = 0
    batch = 0
    while True:
        with conn.transaction():
            deleted = batch_delete(conn, table, cutoff, batch_size)
        if deleted == 0:
            break
        batch += 1
        total += deleted
        print(f"{table} batch {batch}: deleted {deleted}")
    return total


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--days", type=int, default=30)
    parser.add_argument("--batch-size", type=int, default=500)
    args = parser.parse_args()

    dsn = os.environ.get(
        "DATABASE_URL",
        "postgresql://demo:demo_pass@localhost:5432/soft_deletes_demo",
    )
    if dsn.startswith("postgresql+psycopg://"):
        dsn = "postgresql://" + dsn.removeprefix("postgresql+psycopg://")

    cutoff = datetime.now(UTC) - timedelta(days=args.days)
    with psycopg.connect(dsn) as conn:
        backlog, oldest = tombstone_stats(conn)
        print(f"purge_start backlog={backlog} oldest_tombstone={oldest.isoformat() if oldest else 'none'} cutoff={cutoff.isoformat()}")

        totals = {}
        for table in TABLES_IN_DELETE_ORDER:
            totals[table] = purge_table(conn, table, cutoff, args.batch_size)
            print(f"{table} total deleted: {totals[table]}")

        backlog_after, oldest_after = tombstone_stats(conn)
        print(f"purge_end backlog={backlog_after} oldest_tombstone={oldest_after.isoformat() if oldest_after else 'none'}")


if __name__ == "__main__":
    main()
