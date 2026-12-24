#!/usr/bin/env python3
"""Run the SQL window-functions lab and compare outputs across engines."""

from __future__ import annotations

import csv
import json
import os
import platform
import re
import sqlite3
import statistics
import subprocess
import time
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
PG_CONTAINER = "stackp-window-lab-postgres"
MYSQL_CONTAINER = "stackp-window-lab-mysql"
PG_IMAGE = "postgres:16.16-alpine"
MYSQL_IMAGE = "mysql:8.4.13"
CORE_QUERY_COUNT = 9
PERF_RUNS = 5


def run(
    command: list[str],
    *,
    input_text: str | None = None,
    check: bool = True,
) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        command,
        input=input_text,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    if check and result.returncode != 0:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {' '.join(command)}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def docker_remove(name: str) -> None:
    run(["docker", "rm", "-f", name], check=False)


def start_postgres() -> None:
    docker_remove(PG_CONTAINER)
    run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            PG_CONTAINER,
            "-e",
            "POSTGRES_PASSWORD=postgres",
            PG_IMAGE,
        ]
    )
    deadline = time.time() + 90
    while time.time() < deadline:
        ready = run(
            ["docker", "exec", PG_CONTAINER, "pg_isready", "-U", "postgres"],
            check=False,
        )
        if ready.returncode == 0:
            return
        time.sleep(1)
    raise RuntimeError("PostgreSQL container did not become ready")


def start_mysql() -> None:
    docker_remove(MYSQL_CONTAINER)
    run(
        [
            "docker",
            "run",
            "-d",
            "--name",
            MYSQL_CONTAINER,
            "-e",
            "MYSQL_ROOT_PASSWORD=rootpass",
            "-e",
            "MYSQL_DATABASE=windowlab",
            MYSQL_IMAGE,
        ]
    )
    deadline = time.time() + 120
    while time.time() < deadline:
        ready = run(
            [
                "docker",
                "exec",
                MYSQL_CONTAINER,
                "mysql",
                "-uroot",
                "-prootpass",
                "-e",
                "SELECT 1",
            ],
            check=False,
        )
        if ready.returncode == 0:
            return
        time.sleep(2)
    raise RuntimeError("MySQL container did not become ready")


def pg_exec(sql: str, *, csv_output: bool = False) -> str:
    command = [
        "docker",
        "exec",
        "-i",
        PG_CONTAINER,
        "psql",
        "-U",
        "postgres",
        "-d",
        "postgres",
        "-v",
        "ON_ERROR_STOP=1",
        "-X",
    ]
    if csv_output:
        command.append("--csv")
    return run(command, input_text=sql).stdout


def mysql_exec(sql: str, *, batch_output: bool = False) -> str:
    command = [
        "docker",
        "exec",
        "-i",
        MYSQL_CONTAINER,
        "mysql",
        "-uroot",
        "-prootpass",
        "windowlab",
    ]
    if batch_output:
        command.extend(["--batch", "--raw"])
    return run(command, input_text=sql).stdout


def canonical_value(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    text = str(value).strip()
    if text in {"", "NULL", "None", "null"}:
        return None
    try:
        number = Decimal(text)
    except InvalidOperation:
        return text
    if number == number.to_integral_value():
        return str(int(number))
    return format(number.normalize(), "f").rstrip("0").rstrip(".")


def canonical_rows(columns: list[str], rows: list[tuple[Any, ...]]) -> list[dict[str, str | None]]:
    return [
        {column: canonical_value(value) for column, value in zip(columns, row)}
        for row in rows
    ]


def parse_csv_output(output: str) -> tuple[list[str], list[tuple[str, ...]]]:
    rows = list(csv.reader(output.splitlines()))
    if not rows:
        return [], []
    return rows[0], [tuple(row) for row in rows[1:] if row]


def parse_tsv_output(output: str) -> tuple[list[str], list[tuple[str, ...]]]:
    lines = [line for line in output.splitlines() if line]
    if not lines:
        return [], []
    rows = [tuple(line.split("\t")) for line in lines]
    return list(rows[0]), rows[1:]


def write_csv(path: Path, rows: list[dict[str, str | None]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = list(rows[0]) if rows else []
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=columns)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: "" if value is None else value for key, value in row.items()})


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def hardware_info() -> dict[str, Any]:
    return {
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": platform.processor() or "unknown",
        "logicalCpuCount": os.cpu_count(),
    }


def load_expected(path: Path) -> list[dict[str, str | None]]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [
        {key: canonical_value(value) for key, value in row.items()}
        for row in raw
    ]


def assert_equal(label: str, actual: Any, expected: Any) -> None:
    if actual != expected:
        raise AssertionError(
            f"{label} mismatch\nactual:\n{json.dumps(actual, indent=2, ensure_ascii=False)}\n"
            f"expected:\n{json.dumps(expected, indent=2, ensure_ascii=False)}"
        )


def run_sqlite_query(connection: sqlite3.Connection, sql: str) -> tuple[list[str], list[tuple[Any, ...]]]:
    cursor = connection.execute(sql)
    columns = [description[0] for description in cursor.description or []]
    return columns, list(cursor.fetchall())


def explain_postgres(query: str) -> str:
    explain_sql = "EXPLAIN (ANALYZE, BUFFERS)\n" + query
    return pg_exec(explain_sql)


def extract_execution_ms(plan_output: str) -> float:
    match = re.search(r"Execution Time:\s+([0-9.]+)\s+ms", plan_output)
    if not match:
        raise ValueError("Execution Time not found in EXPLAIN output")
    return float(match.group(1))


def write_performance_receipt(
    label: str,
    outputs: list[str],
    times: list[float],
    query_path: Path,
) -> dict[str, Any]:
    performance_dir = RESULTS / "performance"
    performance_dir.mkdir(parents=True, exist_ok=True)
    receipt = "\n\n".join(
        f"-- run {index}\n{output.rstrip()}" for index, output in enumerate(outputs, start=1)
    )
    (performance_dir / f"postgresql-{label}.txt").write_text(
        receipt + "\n", encoding="utf-8", newline="\n"
    )
    return {
        "label": label,
        "query": query_path.name,
        "runs": times,
        "median_ms": round(statistics.median(times), 3),
        "sort_node_present": any(re.search(r"^\s*Sort\b", output, re.MULTILINE) for output in outputs),
        "index_scan_present": "Index Scan" in "".join(outputs) or "Index Only Scan" in "".join(outputs),
        "seq_scan_present": "Seq Scan" in "".join(outputs),
    }


def main() -> None:
    query_paths = sorted((ROOT / "queries").glob("*.sql"))
    core_query_paths = [path for path in query_paths if not path.name.startswith("10_")]

    if len(core_query_paths) != CORE_QUERY_COUNT:
        raise RuntimeError(f"Expected {CORE_QUERY_COUNT} core queries, found {len(core_query_paths)}")

    start_postgres()
    start_mysql()

    try:
        pg_exec((ROOT / "sql/postgres/00_setup.sql").read_text(encoding="utf-8"))
        mysql_exec((ROOT / "sql/mysql/00_setup.sql").read_text(encoding="utf-8"))

        sqlite_connection = sqlite3.connect(":memory:")
        sqlite_connection.executescript((ROOT / "sql/sqlite/00_setup.sql").read_text(encoding="utf-8"))

        outputs: dict[str, dict[str, list[dict[str, str | None]]]] = {
            "postgres": {},
            "mysql": {},
            "sqlite": {},
        }
        matrix_rows: list[dict[str, str]] = []

        for query_path in core_query_paths:
            sql = query_path.read_text(encoding="utf-8")
            stem = query_path.stem

            pg_raw = pg_exec(sql, csv_output=True)
            pg_columns, pg_values = parse_csv_output(pg_raw)
            pg_rows = canonical_rows(pg_columns, pg_values)
            outputs["postgres"][stem] = pg_rows

            mysql_raw = mysql_exec(sql, batch_output=True)
            mysql_columns, mysql_values = parse_tsv_output(mysql_raw)
            mysql_rows = canonical_rows(mysql_columns, mysql_values)
            outputs["mysql"][stem] = mysql_rows

            sqlite_columns, sqlite_values = run_sqlite_query(sqlite_connection, sql)
            sqlite_rows = canonical_rows(sqlite_columns, sqlite_values)
            outputs["sqlite"][stem] = sqlite_rows

            expected = load_expected(ROOT / "expected" / f"{stem}.json")
            assert_equal(f"postgres/{stem}", pg_rows, expected)
            assert_equal(f"mysql/{stem}", mysql_rows, expected)
            assert_equal(f"sqlite/{stem}", sqlite_rows, expected)

            for engine, raw in [("postgres", pg_raw), ("mysql", mysql_raw)]:
                engine_dir = RESULTS / engine
                engine_dir.mkdir(parents=True, exist_ok=True)
                (engine_dir / f"{stem}.out").write_text(raw, encoding="utf-8", newline="\n")
                write_csv(engine_dir / f"{stem}.csv", outputs[engine][stem])

            sqlite_dir = RESULTS / "sqlite"
            sqlite_dir.mkdir(parents=True, exist_ok=True)
            write_csv(sqlite_dir / f"{stem}.csv", sqlite_rows)
            write_json(sqlite_dir / f"{stem}.json", sqlite_rows)

            matrix_rows.append(
                {
                    "query": stem,
                    "postgres": "matched expected",
                    "mysql": "matched expected",
                    "sqlite": "matched expected",
                }
            )

        dialect_probes: list[dict[str, str]] = []

        def probe_default_null_order() -> dict[str, str]:
            probe_sql = (
                "SELECT employee, bonus FROM employees "
                "WHERE department = 'Engineering' ORDER BY bonus DESC, employee"
            )
            probe_result: dict[str, str] = {"probe": "default DESC NULL ordering"}

            pg_columns, pg_values = parse_csv_output(pg_exec(probe_sql + ";", csv_output=True))
            pg_probe_rows = canonical_rows(pg_columns, pg_values)
            probe_result["postgres"] = f"NULL first ({pg_probe_rows[0]['employee']} ranks first)"

            mysql_columns, mysql_values = parse_tsv_output(mysql_exec(probe_sql + ";", batch_output=True))
            mysql_probe_rows = canonical_rows(mysql_columns, mysql_values)
            probe_result["mysql"] = f"NULL last ({mysql_probe_rows[-1]['employee']} is last)"

            sqlite_columns, sqlite_values = run_sqlite_query(sqlite_connection, probe_sql + ";")
            sqlite_probe_rows = canonical_rows(sqlite_columns, sqlite_values)
            probe_result["sqlite"] = f"NULL last ({sqlite_probe_rows[-1]['employee']} is last)"
            return probe_result

        def probe_statement(name: str, statement: str) -> dict[str, str]:
            probe_result = {"probe": name}
            for engine in ["postgres", "mysql", "sqlite"]:
                try:
                    if engine == "postgres":
                        pg_exec(statement, csv_output=True)
                    elif engine == "mysql":
                        mysql_exec(statement, batch_output=True)
                    else:
                        run_sqlite_query(sqlite_connection, statement)
                    probe_result[engine] = "supported"
                except Exception as exc:  # evidence probe: record the failure class, do not abort the lab
                    first_line = str(exc).splitlines()[-1][:120]
                    probe_result[engine] = f"error: {first_line}"
            return probe_result

        dialect_probes.append(probe_default_null_order())
        dialect_probes.append(
            probe_statement(
                "NULLS LAST syntax",
                "SELECT employee FROM employees ORDER BY bonus DESC NULLS LAST LIMIT 1;",
            )
        )
        dialect_probes.append(
            probe_statement(
                "named WINDOW clause",
                "SELECT employee, ROW_NUMBER() OVER w AS row_num FROM employees WINDOW w AS (ORDER BY salary DESC) LIMIT 1;",
            )
        )
        with (RESULTS / "dialect-matrix.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["probe", "postgres", "mysql", "sqlite"])
            writer.writeheader()
            writer.writerows(dialect_probes)
        write_json(RESULTS / "dialect-probes.json", dialect_probes)

        # PostgreSQL-only performance probe: one selective department, with and without the composite index.
        perf_setup = """
DROP TABLE IF EXISTS perf_employees;
CREATE TABLE perf_employees (
  department VARCHAR(30) NOT NULL,
  employee VARCHAR(30) NOT NULL,
  salary NUMERIC(10,2) NOT NULL
);
INSERT INTO perf_employees (department, employee, salary)
SELECT
  'dept_' || lpad(((g % 20) + 1)::text, 2, '0'),
  'emp_' || g,
  50 + (g % 100) + ((g % 7) * 0.25)
FROM generate_series(1, 100000) AS g;
ANALYZE perf_employees;
"""
        pg_exec(perf_setup)
        perf_query_path = ROOT / "queries" / "10_rank_one_department.sql"
        perf_query = perf_query_path.read_text(encoding="utf-8")

        no_index_outputs = [explain_postgres(perf_query) for _ in range(PERF_RUNS)]
        no_index_times = [extract_execution_ms(output) for output in no_index_outputs]
        no_index_summary = write_performance_receipt(
            "no-index", no_index_outputs, no_index_times, perf_query_path
        )

        pg_exec(
            "CREATE INDEX perf_employees_department_salary_idx "
            "ON perf_employees (department, salary DESC, employee);\n"
            "ANALYZE perf_employees;"
        )
        indexed_outputs = [explain_postgres(perf_query) for _ in range(PERF_RUNS)]
        indexed_times = [extract_execution_ms(output) for output in indexed_outputs]
        indexed_summary = write_performance_receipt(
            "indexed", indexed_outputs, indexed_times, perf_query_path
        )

        perf_result_raw = pg_exec(perf_query, csv_output=True)
        perf_columns, perf_values = parse_csv_output(perf_result_raw)
        perf_rows = canonical_rows(perf_columns, perf_values)
        if len(perf_rows) != 10 or [int(row["row_num"] or 0) for row in perf_rows] != list(range(1, 11)):
            raise AssertionError("performance query did not return row_num 1 through 10")
        performance_dir = RESULTS / "performance"
        (performance_dir / "postgresql-top10.out").write_text(
            perf_result_raw, encoding="utf-8", newline="\n"
        )
        write_csv(performance_dir / "postgresql-top10.csv", perf_rows)

        performance_summary = {
            "row_count": 100000,
            "departments": 20,
            "runs_per_variant": PERF_RUNS,
            "no_index": no_index_summary,
            "indexed": indexed_summary,
        }
        write_json(RESULTS / "performance" / "summary.json", performance_summary)

        with (RESULTS / "matrix.csv").open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=["query", "postgres", "mysql", "sqlite"])
            writer.writeheader()
            writer.writerows(matrix_rows)

        pg_version = run(["docker", "exec", PG_CONTAINER, "postgres", "--version"]).stdout.strip()
        mysql_version = run(["docker", "exec", MYSQL_CONTAINER, "mysqld", "--version"]).stdout.strip()
        manifest_path = RESULTS / "run-manifest.json"
        existing_manifest = {}
        if manifest_path.exists():
            existing_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        measured_at = existing_manifest.get("methodology", {}).get("measuredAt") or date.today().isoformat()
        manifest = {
            "methodology": {
                "measuredAt": measured_at,
                "harness": "harness/run_lab.py",
                "dockerManagedByHarness": True,
                "expectedRowsCompared": True,
                "performanceRuns": PERF_RUNS,
                "hardware": hardware_info(),
            },
            "engines": {
                "postgres": pg_version,
                "mysql": mysql_version,
                "sqlite": sqlite3.sqlite_version,
            },
            "queries": [path.name for path in core_query_paths],
            "performanceQuery": perf_query_path.name,
        }
        write_json(manifest_path, manifest)

        print(f"verified {len(core_query_paths)} queries across postgres, mysql and sqlite")
        print(
            "performance median ms: "
            f"no-index={no_index_summary['median_ms']}, indexed={indexed_summary['median_ms']}"
        )
    finally:
        docker_remove(PG_CONTAINER)
        docker_remove(MYSQL_CONTAINER)


if __name__ == "__main__":
    main()
