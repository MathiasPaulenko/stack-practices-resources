"""Run the SQL injection prevention cases against PostgreSQL."""

import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import psycopg
import sqlalchemy

from parameterized_queries import find_active_users, get_users_sorted, search_users_by_name

ATTACK = "x' OR '1'='1"
APOSTROPHE_EMAIL = "o'connor@example.com"
LIKE_INPUT = "50%_off"
MALICIOUS_SORT = "name; DROP TABLE users--"

SEED_ROWS = [
    (1, "Alice Example", "alice@example.com", True, "2026-01-05T10:00:00Z"),
    (2, "Owen O'Connor", APOSTROPHE_EMAIL, True, "2026-01-04T10:00:00Z"),
    (3, "50%_off Promo", "promo@example.com", True, "2026-01-03T10:00:00Z"),
    (4, "50xAoff Clone", "clone@example.com", True, "2026-01-02T10:00:00Z"),
    (5, "Inactive User", "inactive@example.com", False, "2026-01-01T10:00:00Z"),
]


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)


def reset_database(conn, schema):
    if not re.fullmatch(r"[a-z][a-z0-9_]*", schema):
        raise ValueError(f"Invalid lab schema: {schema}")

    conn.execute(f"DROP SCHEMA IF EXISTS {schema} CASCADE")
    conn.execute(f"CREATE SCHEMA {schema}")
    conn.execute(f"SET search_path TO {schema}")
    conn.execute(
        """
        CREATE TABLE users (
            id integer PRIMARY KEY,
            name text NOT NULL,
            email text NOT NULL UNIQUE,
            active boolean NOT NULL,
            created_at timestamptz NOT NULL
        )
        """
    )
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO users (id, name, email, active, created_at) VALUES (%s, %s, %s, %s, %s)",
            SEED_ROWS,
        )


def find_user_concatenated(conn, email):
    query = (
        "SELECT id, name, email FROM users "
        f"WHERE email = '{email}' AND active = true"
    )
    return conn.execute(query).fetchall()


def search_users_unescaped(conn, search_term):
    return conn.execute(
        "SELECT id, name, email FROM users WHERE name LIKE %s ORDER BY name",
        (f"%{search_term}%",),
    ).fetchall()


def sqlalchemy_database_url():
    url = os.environ["DATABASE_URL"]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url.removeprefix("postgresql://")
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url.removeprefix("postgres://")
    return url


def find_users_sqlalchemy_interpolated(engine, schema, email):
    query = sqlalchemy.text(
        "SELECT id, name, email "
        f"FROM {schema}.users WHERE email = '{email}' AND active = true"
    )
    with engine.connect() as conn:
        return conn.execute(query).fetchall()


def find_users_sqlalchemy_bound(engine, schema, email):
    query = sqlalchemy.text(
        "SELECT id, name, email "
        f"FROM {schema}.users WHERE email = :email AND active = true"
    )
    with engine.connect() as conn:
        return conn.execute(query, {"email": email}).fetchall()


def rows_label(count):
    noun = "row" if count == 1 else "rows"
    return f"{count} {noun} returned"


def count_or_error(fn):
    try:
        rows = fn()
    except Exception:
        return "SQL syntax error", None
    return rows_label(len(rows)), rows


def case_result(case_id, case_input, unprotected, protected, passed, details):
    return {
        "case": case_id,
        "input": case_input,
        "unprotected_outcome": unprotected,
        "protected_outcome": protected,
        "passed": passed,
        "details": details,
    }


def run_cases(conn, engine, schema):
    cases = []

    vulnerable_outcome, vulnerable_rows = count_or_error(lambda: find_user_concatenated(conn, ATTACK))
    safe_rows = find_active_users(conn, ATTACK)
    cases.append(
        case_result(
            "classic_injection",
            ATTACK,
            vulnerable_outcome,
            rows_label(len(safe_rows)),
            len(vulnerable_rows or []) == 4 and len(safe_rows) == 0,
            "The concatenated query also returns rows that do not match the email predicate.",
        )
    )

    vulnerable_outcome, vulnerable_rows = count_or_error(
        lambda: find_user_concatenated(conn, APOSTROPHE_EMAIL)
    )
    safe_rows = find_active_users(conn, APOSTROPHE_EMAIL)
    cases.append(
        case_result(
            "legitimate_apostrophe",
            APOSTROPHE_EMAIL,
            vulnerable_outcome,
            rows_label(len(safe_rows)),
            vulnerable_rows is None and len(safe_rows) == 1,
            "Binding fixes correctness for a valid email containing an apostrophe.",
        )
    )

    valid_rows = get_users_sorted(conn, sort_by="name", sort_dir="asc", limit=2)
    rejected = False
    try:
        get_users_sorted(conn, sort_by=MALICIOUS_SORT)
    except ValueError:
        rejected = True
    cases.append(
        case_result(
            "order_by_allowlist",
            MALICIOUS_SORT,
            "payload becomes ORDER BY text",
            "rejected before execution",
            rejected and len(valid_rows) == 2 and valid_rows[0][1] == "50%_off Promo",
            f"Valid sort by name asc starts with {valid_rows[0][1]!r}; the malicious key is rejected.",
        )
    )

    direction_rejected = False
    try:
        get_users_sorted(conn, sort_dir="DESC; DROP TABLE users--")
    except ValueError:
        direction_rejected = True
    cases.append(
        case_result(
            "sort_direction_allowlist",
            "DESC; DROP TABLE users--",
            "payload becomes sort direction text",
            "rejected before execution",
            direction_rejected,
            "Sort direction accepts only ASC or DESC; anything else is rejected before SQL is built.",
        )
    )

    unescaped_rows = search_users_unescaped(conn, LIKE_INPUT)
    escaped_rows = search_users_by_name(conn, LIKE_INPUT)
    cases.append(
        case_result(
            "like_wildcards",
            LIKE_INPUT,
            rows_label(len(unescaped_rows)),
            rows_label(len(escaped_rows)),
            len(unescaped_rows) == 2 and len(escaped_rows) == 1,
            "Both queries bind the pattern; only the escaped one treats % and _ as literals.",
        )
    )

    orm_unsafe_rows = find_users_sqlalchemy_interpolated(engine, schema, ATTACK)
    orm_safe_rows = find_users_sqlalchemy_bound(engine, schema, ATTACK)
    cases.append(
        case_result(
            "orm_raw_escape_hatch",
            ATTACK,
            rows_label(len(orm_unsafe_rows)),
            rows_label(len(orm_safe_rows)),
            len(orm_unsafe_rows) == 4 and len(orm_safe_rows) == 0,
            "Interpolating into SQLAlchemy text() reopens injection; bound parameters keep the value as data.",
        )
    )

    conn.execute(
        "INSERT INTO users (id, name, email, active, created_at) VALUES (%s, %s, %s, %s, %s)",
        (100, "Mallory", ATTACK, True, "2026-01-06T10:00:00Z"),
    )
    stored_email = conn.execute("SELECT email FROM users WHERE id = 100").fetchone()[0]
    unsafe_rows = find_user_concatenated(conn, stored_email)
    safe_rows = find_active_users(conn, stored_email)
    cases.append(
        case_result(
            "second_order_injection",
            "stored email reused in a later query",
            rows_label(len(unsafe_rows)),
            rows_label(len(safe_rows)),
            len(unsafe_rows) == 5 and len(safe_rows) == 1,
            "The insert was parameterized; concatenating the stored value later reopens the hole.",
        )
    )

    return cases


def write_outputs(payload):
    results_dir = Path("/results")
    results_dir.mkdir(parents=True, exist_ok=True)
    json_path = results_dir / "python.json"
    txt_path = results_dir / "python.txt"
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = [f"python harness — {payload['driver']} — {payload['database_version']}"]
    for item in payload["cases"]:
        status = "PASS" if item["passed"] else "FAIL"
        lines.append(
            f"{status} {item['case']}: unprotected={item['unprotected_outcome']}; "
            f"protected={item['protected_outcome']}"
        )
    txt_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    schema = os.environ.get("LAB_SCHEMA", "python_lab")
    engine = sqlalchemy.create_engine(sqlalchemy_database_url())
    try:
        with connect() as conn:
            reset_database(conn, schema)
            database_version = conn.execute("SELECT version()").fetchone()[0]
            cases = run_cases(conn, engine, schema)
    finally:
        engine.dispose()

    payload = {
        "stack": "python",
        "driver": f"psycopg {psycopg.__version__}; SQLAlchemy {sqlalchemy.__version__}",
        "database_version": database_version,
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "cases": cases,
        "all_passed": all(item["passed"] for item in cases),
    }
    write_outputs(payload)
    print((Path("/results") / "python.txt").read_text(encoding="utf-8"))
    if not payload["all_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
