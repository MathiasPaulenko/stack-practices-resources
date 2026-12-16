#!/usr/bin/env python3
"""Generate the support matrix published with the recursive-CTE recipe."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
HARNESS = RESULTS / "harness-results.json"
OUT = RESULTS / "engine-matrix.json"


def main() -> None:
    harness = json.loads(HARNESS.read_text(encoding="utf-8"))
    executed = harness["summary"]["failed"] == 0

    rows = [
        {
            "engine": "PostgreSQL 16",
            "status": "executed" if executed else "failed",
            "recursive_keyword": "WITH RECURSIVE",
            "recursion_guard": "depth predicate; no small engine default cap",
            "path_type": "typed arrays; string paths also work",
            "native_order_cycle": "SEARCH and CYCLE since PostgreSQL 14",
            "notes": "reference dialect for the page; array membership avoids substring false positives",
        },
        {
            "engine": "MySQL 8.4",
            "status": "executed" if executed else "failed",
            "recursive_keyword": "WITH RECURSIVE",
            "recursion_guard": "cte_max_recursion_depth, default 1000; depth predicate",
            "path_type": "delimited strings; no array type",
            "native_order_cycle": "no SEARCH/CYCLE clause",
            "notes": "use CONCAT; || is not portable string concatenation in default SQL modes",
        },
        {
            "engine": "SQLite 3.x",
            "status": "executed" if executed else "failed",
            "recursive_keyword": "WITH RECURSIVE accepted; RECURSIVE is optional",
            "recursion_guard": "depth predicate; no small engine default cap",
            "path_type": "delimited strings; no array type",
            "native_order_cycle": "no SEARCH/CYCLE clause",
            "notes": "embedded copy in the harness; DECIMAL behaves differently, so expected values are canonicalized",
        },
        {
            "engine": "SQL Server 2022",
            "status": "executed" if executed else "failed",
            "recursive_keyword": "WITH (omit RECURSIVE)",
            "recursion_guard": "OPTION (MAXRECURSION n); default 100",
            "path_type": "delimited strings; no array type",
            "native_order_cycle": "no SEARCH/CYCLE clause",
            "notes": "string concatenation needs explicit CAST/CONVERT types; MAXRECURSION 0 removes the safety net",
        },
        {
            "engine": "Snowflake",
            "status": "docs-only",
            "recursive_keyword": "documents recursive WITH and CONNECT BY",
            "recursion_guard": "check the current account/docs before relying on a limit",
            "path_type": "CONNECT BY exposes SYS_CONNECT_BY_PATH",
            "native_order_cycle": "CONNECT BY syntax; not executed here",
            "notes": "included because search demand is real, but no Snowflake account was available to this harness",
        },
    ]

    payload = {
        "methodology": {
            "date": harness["methodology"]["date"],
            "command": harness["methodology"]["command"],
            "executed_checks": harness["summary"],
            "meaning": "executed means the shared fixture produced byte-equivalent canonical outputs in run_harness.py; docs-only means syntax is documented but unverified here",
        },
        "rows": rows,
    }
    OUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
