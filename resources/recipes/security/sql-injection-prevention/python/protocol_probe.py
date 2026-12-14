"""Emit concatenated and bound probe queries for PostgreSQL statement logs."""

import os

import psycopg

ATTACK = "x' OR '1'='1"
SEED_ROWS = [
    (1, "Alice Example", "alice@example.com", True),
    (2, "Owen O'Connor", "o'connor@example.com", True),
    (3, "Inactive User", "inactive@example.com", False),
]


def main():
    with psycopg.connect(os.environ["DATABASE_URL"], autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS protocol_probe_users")
        conn.execute(
            """
            CREATE TABLE protocol_probe_users (
                id integer PRIMARY KEY,
                name text NOT NULL,
                email text NOT NULL UNIQUE,
                active boolean NOT NULL
            )
            """
        )
        with conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO protocol_probe_users (id, name, email, active) VALUES (%s, %s, %s, %s)",
                SEED_ROWS,
            )

        concatenated = (
            "/* probe concatenated */ SELECT id, name, email FROM protocol_probe_users "
            f"WHERE email = '{ATTACK}' AND active = true"
        )
        concatenated_rows = conn.execute(concatenated).fetchall()
        print(f"concatenated probe rows={len(concatenated_rows)}")

        bound_rows = conn.execute(
            "/* probe bound */ SELECT id, name, email FROM protocol_probe_users "
            "WHERE email = %s AND active = true",
            (ATTACK,),
        ).fetchall()
        print(f"bound probe rows={len(bound_rows)}")


if __name__ == "__main__":
    main()
