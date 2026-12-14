"""Render compact evidence tables from the soft-delete harness JSON outputs."""
from __future__ import annotations

import csv
import json
from datetime import datetime, UTC
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def load(name: str) -> dict:
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def filtered(data: dict, key: str) -> str:
    return "filtered" if data[key] else "FAIL"


def display_sql(statement: str) -> str:
    return chr(10).join(line.rstrip() for line in statement.strip().splitlines())


def pick_soft_delete_update(statements: list[str], table: str) -> str:
    for statement in statements:
        normalized = statement.strip().lower()
        if not normalized.startswith("update") or table.lower() not in normalized or " set " not in normalized:
            continue
        set_clause = normalized.split(" set ", 1)[1].split(" where", 1)[0]
        if "deleted_at" in set_clause:
            return display_sql(statement)
    return ""


def pick_statement(statements: list[str], starts_with: str, needle: str, table: str) -> str:
    for statement in statements:
        normalized = statement.strip().lower().replace('"', '')
        if (
            normalized.startswith(starts_with.lower())
            and needle.lower() in normalized
            and table.lower() in normalized
        ):
            return display_sql(statement)
    return ""


def main() -> None:
    python = load("orm_python.json")
    javascript = load("orm_javascript.json")
    java = load("orm_java.json")
    harnesses = [python, javascript, java]
    generated_at = datetime.now(UTC).isoformat(timespec="seconds")

    headers = [
        "Behavior verified on PostgreSQL 16",
        f"SQLAlchemy {python['version']}",
        f"Sequelize {javascript['version']}",
        f"Hibernate {java['version']}",
    ]
    rows = [
        [
            "Soft-delete write",
            python["soft_delete_mode"],
            javascript["soft_delete_mode"],
            java["soft_delete_mode"],
        ],
        [
            "Normal ORM select",
            filtered(python, "select_filter_passed"),
            filtered(javascript, "select_filter_passed"),
            filtered(java, "select_filter_passed"),
        ],
        [
            "Eager relationship load",
            filtered(python, "relationship_filter_passed"),
            filtered(javascript, "relationship_filter_passed"),
            filtered(java, "relationship_filter_passed"),
        ],
        [
            "Intentional include-deleted read",
            python["escape_hatch_mode"],
            javascript["escape_hatch_mode"],
            java["escape_hatch_mode"],
        ],
        [
            "Raw SQL against the table",
            "bypassed" if python["raw_sql_bypassed"] else "FAIL",
            "bypassed" if javascript["raw_sql_bypassed"] else "FAIL",
            "bypassed" if java["raw_sql_bypassed"] else "FAIL",
        ],
        [
            "deleted_by write",
            python["actor_write_mode"],
            javascript["actor_write_mode"],
            java["actor_write_mode"],
        ],
        [
            "Hard delete path",
            python["hard_delete_mode"],
            javascript["hard_delete_mode"],
            java["hard_delete_mode"],
        ],
    ]

    markdown = "\n".join([
        "# ORM behavior matrix",
        "",
        f"Generated: {generated_at}. Each row comes from the harness outputs in this directory; the raw JSON and SQL logs are beside it.",
        "",
        "| " + " | ".join(headers) + " |",
        "|---|---|---|---|",
        *["| " + " | ".join(row) + " |" for row in rows],
        "",
    ])

    with (RESULTS / "orm-comparison.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(headers)
        writer.writerows(rows)

    excerpts = ["# Emitted SQL excerpts", "", f"Generated: {generated_at}. Statements captured by the three harnesses.", ""]
    for data in harnesses:
        statements = data["sql_statements"]
        update = pick_soft_delete_update(statements, table="users")
        select = pick_statement(statements, "select", "deleted_at IS NULL", table="users")
        delete = pick_statement(statements, "delete", "", table="users")
        excerpts.extend([
            f"## {data['orm']} {data['version']}",
            "",
            "```sql",
            update,
            select,
            delete,
            "```",
            "",
        ])

    (RESULTS / "orm-comparison.md").write_text(markdown, encoding="utf-8")
    (RESULTS / "orm-sql-excerpts.md").write_text("\n".join(excerpts), encoding="utf-8")
    print(markdown)


if __name__ == "__main__":
    main()
