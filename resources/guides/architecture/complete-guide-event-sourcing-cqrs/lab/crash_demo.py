"""Print the naive-versus-idempotent projection crash demonstration."""
from __future__ import annotations

import psycopg

from .measure import crash_transcript
from .projection import run_crash_experiment

POSTGRES_DSN = "host=localhost port=55432 dbname=es_cqrs_lab user=lab password=lab"


def main() -> None:
    conn = psycopg.connect(POSTGRES_DSN, autocommit=True)
    try:
        naive = run_crash_experiment(conn, "naive")
        idempotent = run_crash_experiment(conn, "idempotent")
    finally:
        conn.close()
    print(crash_transcript(naive, idempotent), end="")


if __name__ == "__main__":
    main()
