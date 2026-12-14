"""Probe unique-constraint behavior for soft-deleted rows in PostgreSQL, MySQL, and SQLite.

The script uses only the Python standard library plus the database services from
docker-compose. It writes machine-readable JSON, a compact markdown matrix, and
raw error excerpts to ../results.
"""
from __future__ import annotations

import json
import sqlite3
import subprocess
from datetime import datetime, UTC
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def run_command(args: list[str], input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=ROOT,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )


def compose(args: list[str], input_text: str | None = None) -> subprocess.CompletedProcess[str]:
    return run_command(["docker", "compose", *args], input_text)


def run_pg(sql: str) -> subprocess.CompletedProcess[str]:
    return compose([
        "exec", "-T", "postgres", "psql",
        "-U", "demo", "-d", "soft_deletes_demo",
        "-v", "ON_ERROR_STOP=1", "-tA", "-c", sql,
    ])


def run_mysql(sql: str) -> subprocess.CompletedProcess[str]:
    return compose([
        "exec", "-T", "mysql", "mysql",
        "-uroot", "-prootpass", "soft_deletes_demo", "-N", "-B", "-e", sql,
    ])


def reset_postgres() -> None:
    schema = (ROOT / "sql/schema_postgres.sql").read_text(encoding="utf-8")
    result = compose([
        "exec", "-T", "postgres", "psql",
        "-U", "demo", "-d", "soft_deletes_demo", "-v", "ON_ERROR_STOP=1",
    ], schema)
    if result.returncode != 0:
        raise RuntimeError(result.stderr or result.stdout)


def reset_mysql() -> None:
    schema = (ROOT / "sql/schema_mysql.sql").read_text(encoding="utf-8")
    result = compose([
        "exec", "-T", "mysql", "mysql",
        "-uroot", "-prootpass", "soft_deletes_demo",
    ], schema)
    if result.returncode != 0:
        raise RuntimeError(result.stderr or result.stdout)


MYSQL_PASSWORD_WARNING = "Using a password on the command line interface can be insecure"


def first_error(result: subprocess.CompletedProcess[str]) -> str:
    # The mysql client prints its password warning to stderr before anything
    # else; the real error lines follow it. Skip the noise instead of taking
    # the first stderr line blindly.
    meaningful = [
        line.strip()
        for line in (result.stderr or "").splitlines()
        if line.strip() and MYSQL_PASSWORD_WARNING not in line
    ]
    if meaningful:
        return meaningful[0]
    stdout = (result.stdout or "").strip()
    return stdout.splitlines()[0] if stdout else ""


def probe(label: str, runner, sql: str, expect_success: bool, steps: list[dict]) -> bool:
    result = runner(sql)
    success = result.returncode == 0
    steps.append({
        "label": label,
        "sql": sql,
        "expected": "success" if expect_success else "error",
        "success": success,
        "output": first_error(result) or result.stdout.strip(),
    })
    return success == expect_success


def postgres_probe() -> dict:
    reset_postgres()
    steps: list[dict] = []
    probe("insert active Ana", run_pg, "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Ana')", True, steps)
    duplicate_rejected = probe("duplicate active Ana", run_pg, "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Duplicate')", False, steps)
    probe("soft-delete first Ana", run_pg, "UPDATE users SET deleted_at = now() WHERE id = 1", True, steps)
    reinsert_allowed = probe("reinsert Ana after soft delete", run_pg, "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Ana new')", True, steps)
    duplicate_after_reinsert_rejected = probe("duplicate active Ana after reinsert", run_pg, "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Duplicate again')", False, steps)
    upsert_without_predicate_fails = probe(
        "upsert without partial-index predicate",
        run_pg,
        "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Upsert') ON CONFLICT (email) DO NOTHING",
        False,
        steps,
    )
    upsert_with_predicate_works = probe(
        "upsert with partial-index predicate",
        run_pg,
        "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Upsert') ON CONFLICT (email) WHERE deleted_at IS NULL DO UPDATE SET name = EXCLUDED.name",
        True,
        steps,
    )
    fk_to_email_fails = probe(
        "foreign key references email",
        run_pg,
        "CREATE TABLE user_notes(id bigint primary key, email varchar(255) REFERENCES users(email))",
        False,
        steps,
    )
    version = run_pg("SHOW server_version").stdout.strip()
    return {
        "engine": "PostgreSQL",
        "version": version,
        "strategy": "partial unique index on users(email) where deleted_at is null",
        "duplicate_active_rejected": duplicate_rejected and duplicate_after_reinsert_rejected,
        "reinsert_after_soft_delete_allowed": reinsert_allowed,
        "edge": "ON CONFLICT (email) fails without the partial-index predicate; a foreign key cannot reference email through the partial index",
        "checks": {
            "upsert_without_predicate_fails": upsert_without_predicate_fails,
            "upsert_with_predicate_works": upsert_with_predicate_works,
            "fk_to_email_fails": fk_to_email_fails,
        },
        "steps": steps,
    }


def mysql_probe() -> dict:
    reset_mysql()
    steps: list[dict] = []
    probe("insert active Ana", run_mysql, "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Ana')", True, steps)
    duplicate_rejected = probe("duplicate active Ana", run_mysql, "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Duplicate')", False, steps)
    probe("soft-delete first Ana", run_mysql, "UPDATE users SET deleted_at = UTC_TIMESTAMP(6) WHERE id = 1", True, steps)
    reinsert_allowed = probe("reinsert Ana after soft delete", run_mysql, "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Ana new')", True, steps)
    duplicate_after_reinsert_rejected = probe("duplicate active Ana after reinsert", run_mysql, "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Duplicate again')", False, steps)
    upsert_works = probe(
        "upsert through generated active_email",
        run_mysql,
        "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Upsert') AS new ON DUPLICATE KEY UPDATE name = new.name",
        True,
        steps,
    )
    version = run_mysql("SELECT VERSION()").stdout.strip()
    return {
        "engine": "MySQL",
        "version": version,
        "strategy": "stored generated active_email column plus a normal unique key",
        "duplicate_active_rejected": duplicate_rejected and duplicate_after_reinsert_rejected,
        "reinsert_after_soft_delete_allowed": reinsert_allowed,
        "edge": "ON DUPLICATE KEY UPDATE works because the generated active_email column carries the unique key",
        "checks": {"upsert_works": upsert_works},
        "steps": steps,
    }


def sqlite_probe() -> dict:
    steps: list[dict] = []
    naive = sqlite3.connect(":memory:")
    naive.execute("CREATE TABLE naive_users(id INTEGER PRIMARY KEY, email TEXT NOT NULL, deleted_at TEXT, UNIQUE(email, deleted_at))")
    naive.execute("INSERT INTO naive_users(email, deleted_at) VALUES ('ana@example.com', NULL)")
    naive_duplicate_accepted = False
    try:
        naive.execute("INSERT INTO naive_users(email, deleted_at) VALUES ('ana@example.com', NULL)")
        naive.commit()
        naive_duplicate_accepted = True
        naive_output = "second active row accepted"
    except sqlite3.Error as exc:
        naive_output = str(exc)
    steps.append({
        "label": "naive UNIQUE(email, deleted_at) duplicate active row",
        "sql": "INSERT INTO naive_users(email, deleted_at) VALUES ('ana@example.com', NULL)",
        "expected": "accepted (the design flaw being demonstrated)",
        "success": naive_duplicate_accepted,
        "output": naive_output,
    })
    naive.close()

    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE users(id INTEGER PRIMARY KEY, email TEXT NOT NULL, name TEXT, deleted_at TEXT)")
    conn.execute("CREATE UNIQUE INDEX idx_users_email_active ON users(email) WHERE deleted_at IS NULL")

    def run_sqlite(sql: str) -> subprocess.CompletedProcess[str]:
        try:
            conn.execute(sql)
            conn.commit()
            return subprocess.CompletedProcess(["sqlite3"], 0, "", "")
        except sqlite3.Error as exc:
            return subprocess.CompletedProcess(["sqlite3"], 1, "", str(exc))

    probe("insert active Ana", run_sqlite, "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Ana')", True, steps)
    duplicate_rejected = probe("duplicate active Ana", run_sqlite, "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Duplicate')", False, steps)
    probe("soft-delete first Ana", run_sqlite, "UPDATE users SET deleted_at = datetime('now') WHERE id = 1", True, steps)
    reinsert_allowed = probe("reinsert Ana after soft delete", run_sqlite, "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Ana new')", True, steps)
    duplicate_after_reinsert_rejected = probe("duplicate active Ana after reinsert", run_sqlite, "INSERT INTO users(email, name) VALUES ('ana@example.com', 'Duplicate again')", False, steps)
    conn.close()

    return {
        "engine": "SQLite",
        "version": sqlite3.sqlite_version,
        "strategy": "partial unique index on users(email) where deleted_at is null",
        "duplicate_active_rejected": duplicate_rejected and duplicate_after_reinsert_rejected,
        "reinsert_after_soft_delete_allowed": reinsert_allowed,
        "edge": "UNIQUE(email, deleted_at) accepted two active rows because both deleted_at values were NULL; the partial unique index rejected them",
        "checks": {"naive_composite_accepts_duplicate_active": naive_duplicate_accepted},
        "steps": steps,
    }


def yes_no(value: bool, yes: str, no: str) -> str:
    return yes if value else no


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    probes = [postgres_probe(), mysql_probe(), sqlite_probe()]
    generated_at = datetime.now(UTC).isoformat(timespec="seconds")

    rows = []
    for probe_result in probes:
        rows.append(
            "| {engine} {version} | {strategy} | {duplicate} | {reinsert} | {edge} |".format(
                engine=probe_result["engine"],
                version=probe_result["version"].split()[0],
                strategy=probe_result["strategy"],
                duplicate=yes_no(probe_result["duplicate_active_rejected"], "rejected", "FAIL"),
                reinsert=yes_no(probe_result["reinsert_after_soft_delete_allowed"], "allowed", "FAIL"),
                edge=probe_result["edge"],
            )
        )

    markdown = "\n".join([
        "# Unique constraint experiment",
        "",
        f"Run date: {generated_at}. Services came from this directory's docker-compose.yml; SQLite used Python's embedded sqlite3.",
        "",
        "| Engine | Working design | Duplicate active row | Same email after soft delete | Observed edge |",
        "|---|---|---|---|---|",
        *rows,
        "",
    ])

    errors = []
    for probe_result in probes:
        errors.append(f"## {probe_result['engine']} {probe_result['version']}")
        for step in probe_result["steps"]:
            if step["output"]:
                errors.append(f"- {step['label']}: {step['output']}")
        errors.append("")

    (RESULTS / "unique-constraints.json").write_text(json.dumps({"generated_at": generated_at, "probes": probes}, indent=2), encoding="utf-8")
    (RESULTS / "unique-constraints.md").write_text(markdown, encoding="utf-8")
    (RESULTS / "unique-constraints-errors.txt").write_text("\n".join(errors), encoding="utf-8")

    failed = [
        f"{p['engine']}:{name}"
        for p in probes
        for name, ok in {
            "duplicate_active_rejected": p["duplicate_active_rejected"],
            "reinsert_after_soft_delete_allowed": p["reinsert_after_soft_delete_allowed"],
            **p["checks"],
        }.items()
        if not ok
    ]
    if failed:
        raise SystemExit(f"unique constraint probe failed: {failed}")
    print(markdown)


if __name__ == "__main__":
    main()
