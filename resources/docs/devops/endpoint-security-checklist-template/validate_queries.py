#!/usr/bin/env python3
"""Validate osquery SQL query files against pinned .table spec files.

This validator exists because the original version of these queries was copied
from documentation and blog posts, and every single one of them was wrong in a
way that only appears when you run them: nonexistent columns, tables that do not
exist on the target platform, and a join pattern that osquery does not support.
Schema validation is not optional hygiene for osquery SQL — it is the difference
between a compliance signal and a silent empty result.

What it checks, per statement:
  1. Every table referenced in FROM/JOIN exists in the pinned specs.
  2. Every table exists on the platforms the query claims to support
     (per-query `[windows]`/`[macos]`/`[linux]`/`[macos+linux]`/`[all]` tags,
     or a file-level `-- platforms:` claim).
  3. Every qualified column reference (alias.column) exists in the table the
     alias points to.
  4. Every bare column in SELECT/WHERE exists in at least one table in scope.

It is deliberately small and opinionated: it validates the controlled query
files in this directory, not arbitrary SQL. stdlib only.

Usage:
  python validate_queries.py queries/endpoint-compliance.sql
  python validate_queries.py queries/legacy-queries-2026.sql --claim-platforms=windows,macos,linux

`--claim-platforms` applies a platform claim to every untagged statement; use
it to test files that claim cross-platform support in prose (the legacy file
claims "works on Windows, macOS and Linux" in a comment, which is exactly the
claim this validator disproves).
Exit code 1 if any error is found, 0 if the file is clean.
"""

from __future__ import annotations

import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

SPECS_DIR = Path(__file__).parent / "specs" / "osquery-5.24.1"

# Which platforms a spec directory implies, mirroring osquery's build layout:
# specs at the root build for all three desktop platforms; platform subdirs
# restrict availability. posix/ is macOS + Linux, linwin/ Linux + Windows,
# macwin/ macOS + Windows. utility/ tables are osquery meta tables present
# everywhere; denylist/ is not a table source.
DIR_PLATFORMS = {
    ".": {"windows", "macos", "linux"},
    "posix": {"macos", "linux"},
    "darwin": {"macos"},
    "linux": {"linux"},
    "windows": {"windows"},
    "linwin": {"linux", "windows"},
    "macwin": {"macos", "windows"},
    "utility": {"windows", "macos", "linux"},
}
SKIP_DIRS = {"denylist"}

SQL_KEYWORDS = {
    "select", "distinct", "from", "join", "left", "right", "inner", "outer",
    "cross", "on", "where", "and", "or", "not", "in", "like", "as", "order",
    "by", "group", "having", "limit", "offset", "union", "all", "case", "when",
    "then", "else", "end", "is", "null", "count", "is", "between", "exists",
    "asc", "desc",
}


@dataclass
class TableSpec:
    name: str
    columns: set[str]
    platforms: set[str]
    spec_path: str


@dataclass
class Statement:
    index: int
    sql: str
    platforms: set[str] = field(default_factory=set)
    label: str = ""


def load_specs(specs_dir: Path) -> dict[str, TableSpec]:
    tables: dict[str, TableSpec] = {}
    for spec_file in sorted(specs_dir.rglob("*.table")):
        rel = spec_file.relative_to(specs_dir)
        top = rel.parts[0] if len(rel.parts) > 1 else "."
        if top in SKIP_DIRS:
            continue
        platforms = DIR_PLATFORMS.get(top)
        if platforms is None:
            continue
        text = spec_file.read_text(encoding="utf-8")
        name_match = re.search(r'table_name\("(\w+)"', text)
        if not name_match:
            continue
        columns = set(re.findall(r'Column\("(\w+)"', text))
        tables[name_match.group(1)] = TableSpec(
            name=name_match.group(1),
            columns=columns,
            platforms=platforms,
            spec_path=str(rel),
        )
    return tables


def split_statements(sql_text: str) -> list[Statement]:
    """Split a query file into statements, keeping their leading comments.

    Platform tags come from `-- [windows]`-style comments immediately attached
    to the statement, or a file-level `-- platforms: windows,macos,linux` claim.
    """
    file_platforms: set[str] = set()
    file_claim = re.search(r"--\s*platforms:\s*([^\n]+)", sql_text)
    if file_claim:
        file_platforms = {
            p.strip() for p in re.split(r"[,\s+]+", file_claim.group(1)) if p.strip()
        }

    statements: list[Statement] = []
    # Line-based scan: a statement closes when a non-comment line ends with ';'.
    # Splitting naively on ';' breaks when a comment contains one (the alf notes
    # do), so comments and SQL are tracked separately per statement.
    idx = 0
    pending_comments: list[str] = []
    sql_lines: list[str] = []
    stmt_comments: list[str] = []

    def close_statement() -> None:
        nonlocal idx, sql_lines, stmt_comments
        sql = "\n".join(sql_lines).strip().rstrip(";")
        if sql:
            idx += 1
            platforms: set[str] = set()
            label = ""
            for comment in stmt_comments:
                tag = re.search(r"\[(windows|macos\+linux|macos|linux|all)\]", comment)
                if tag:
                    tagvalue = tag.group(1)
                    if tagvalue == "all":
                        platforms = {"windows", "macos", "linux"}
                    elif tagvalue == "macos+linux":
                        platforms = {"macos", "linux"}
                    else:
                        platforms = {tagvalue}
                    label = tag.group(1)
            if not platforms and file_platforms:
                platforms = set(file_platforms)
                label = "file-claim"
            statements.append(Statement(index=idx, sql=sql, platforms=platforms, label=label))
        sql_lines = []
        stmt_comments = []

    for line in sql_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("--") and not sql_lines:
            pending_comments.append(stripped)
            continue
        if stripped.startswith("--"):
            continue  # inline trailing comments inside a statement: ignore
        if not sql_lines:
            stmt_comments = pending_comments
            pending_comments = []
        sql_lines.append(line)
        if stripped.endswith(";"):
            close_statement()
    close_statement()
    return statements


def parse_tables(sql: str) -> dict[str, str]:
    """Map alias -> table for every FROM/JOIN in a statement."""
    alias_map: dict[str, str] = {}
    keyword_boundary = (
        r"(?!on\b|where\b|join\b|inner\b|left\b|right\b|cross\b|group\b|order\b"
        r"|limit\b|having\b|union\b|offset\b)"
    )
    for match in re.finditer(
        r"\b(?:from|join)\s+(\w+)(?:\s+(?:as\s+)?" + keyword_boundary + r"(\w+))?",
        sql,
        re.IGNORECASE,
    ):
        table = match.group(1)
        alias = match.group(2)
        if alias and alias.lower() in SQL_KEYWORDS:
            alias = None
        alias_map[alias or table] = table
        alias_map.setdefault(table, table)
    return alias_map


def validate_statement(
    stmt: Statement, tables: dict[str, TableSpec]
) -> list[str]:
    errors: list[str] = []
    sql = stmt.sql
    alias_map = parse_tables(sql)

    if not alias_map:
        errors.append(f"statement {stmt.index}: no FROM clause found")
        return errors

    scope_columns: set[str] = set()
    for table in set(alias_map.values()):
        spec = tables.get(table)
        if spec is None:
            errors.append(
                f"statement {stmt.index}: table `{table}` does not exist in pinned osquery specs"
            )
            continue
        scope_columns |= spec.columns
        if stmt.platforms:
            missing = stmt.platforms - spec.platforms
            if missing:
                errors.append(
                    f"statement {stmt.index}: table `{table}` does not exist on "
                    f"{sorted(missing)} (spec `{spec.spec_path}` builds only for {sorted(spec.platforms)})"
                )

    # Qualified references: alias.column
    for match in re.finditer(r"\b(\w+)\.(\w+)\b", sql):
        alias, column = match.group(1), match.group(2)
        table = alias_map.get(alias)
        if table is None:
            continue  # not a table alias — e.g. inside a string literal
        spec = tables.get(table)
        if spec is not None and column not in spec.columns:
            errors.append(
                f"statement {stmt.index}: column `{column}` does not exist in `{table}` "
                f"(qualified as {alias}.{column})"
            )

    # Bare columns in SELECT/WHERE: identifiers that are not keywords, not
    # aliases, not qualified, not numbers, not inside string literals.
    sql_no_strings = re.sub(r"'[^']*'", "''", sql)
    tokens = set(re.findall(r"\b[a-zA-Z_]\w*\b", sql_no_strings))
    aliases = set(alias_map.keys())
    table_names = set(alias_map.values())
    select_aliases = {m.group(1) for m in re.finditer(r"\bas\s+(\w+)", sql, re.IGNORECASE)}
    for token in sorted(tokens):
        low = token.lower()
        if low in SQL_KEYWORDS or token in aliases or token in table_names or token in select_aliases:
            continue
        if re.search(rf"\b\w+\.{token}\b", sql):
            continue  # validated as qualified reference
        if token not in scope_columns:
            # Not a column of any table in scope. Only report if it appears in
            # a column position (SELECT list or WHERE), heuristically: skip
            # function-like tokens followed by '('.
            if re.search(rf"\b{token}\s*\(", sql):
                continue
            errors.append(
                f"statement {stmt.index}: bare identifier `{token}` is not a column of any table in scope"
            )
    return errors


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    if len(args) != 1:
        print(__doc__)
        return 2
    query_file = Path(args[0])
    claim_platforms: set[str] = set()
    for flag in flags:
        if flag.startswith("--claim-platforms="):
            claim_platforms = {
                p.strip() for p in flag.split("=", 1)[1].split(",") if p.strip()
            }
    tables = load_specs(SPECS_DIR)
    print(f"Loaded {len(tables)} table specs from {SPECS_DIR.name}/")
    print(f"Validating {query_file}\n")

    statements = split_statements(query_file.read_text(encoding="utf-8"))
    if claim_platforms:
        for stmt in statements:
            if not stmt.platforms:
                stmt.platforms = set(claim_platforms)
                stmt.label = "cli-claim"
    total_errors = 0
    for stmt in statements:
        errors = validate_statement(stmt, tables)
        label = stmt.label or "untagged"
        if errors:
            total_errors += len(errors)
            print(f"statement {stmt.index} [{label}]: {len(errors)} error(s)")
            for error in errors:
                print(f"  - {error}")
        else:
            print(f"statement {stmt.index} [{label}]: ok")

    print()
    if total_errors:
        print(f"FAIL: {total_errors} error(s) found")
        return 1
    print("PASS: all statements valid against pinned specs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
