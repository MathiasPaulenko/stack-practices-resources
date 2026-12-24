#!/usr/bin/env python3
"""Measure how the selective top-10 window query scales with and without the composite index."""

from __future__ import annotations

import csv
import json
import os
import platform
import re
import statistics
import subprocess
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "scaling"
PG_CONTAINER = "stackp-window-scaling-postgres"
PG_IMAGE = "postgres:16.16-alpine"
SCALES = [10_000, 100_000, 500_000, 1_000_000]
WARMUPS = 2
RUNS = 5
MEASURED_DATE = "2026-12-24"

QUERY = """SELECT
  department,
  employee,
  salary,
  ROW_NUMBER() OVER (
    PARTITION BY department
    ORDER BY salary DESC, employee
  ) AS row_num
FROM scaling_employees
WHERE department = 'dept_01'
ORDER BY salary DESC, employee
LIMIT 10;
"""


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


def pg_exec(sql: str) -> str:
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
    return run(command, input_text=sql).stdout


def explain(query: str) -> str:
    return pg_exec("EXPLAIN (ANALYZE, BUFFERS)\n" + query)


def extract_execution_ms(plan_output: str) -> float:
    match = re.search(r"Execution Time:\s+([0-9.]+)\s+ms", plan_output)
    if not match:
        raise ValueError("Execution Time not found in EXPLAIN output")
    return float(match.group(1))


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


def build_table(rows: int) -> None:
    pg_exec(
        f"""
DROP TABLE IF EXISTS scaling_employees;
CREATE TABLE scaling_employees (
  department VARCHAR(30) NOT NULL,
  employee VARCHAR(30) NOT NULL,
  salary NUMERIC(10,2) NOT NULL
);
INSERT INTO scaling_employees (department, employee, salary)
SELECT
  'dept_' || lpad(((g % 20) + 1)::text, 2, '0'),
  'emp_' || g,
  50 + (g % 100) + ((g % 7) * 0.25)
FROM generate_series(1, {rows}) AS g;
ANALYZE scaling_employees;
"""
    )


def measure_variant(label: str) -> dict[str, Any]:
    for _ in range(WARMUPS):
        explain(QUERY)
    outputs = []
    times = []
    for _ in range(RUNS):
        output = explain(QUERY)
        outputs.append(output)
        times.append(extract_execution_ms(output))
    return {
        "label": label,
        "runs": times,
        "median_ms": round(statistics.median(times), 3),
        "seq_scan_present": "Seq Scan" in "".join(outputs),
        "sort_node_present": any(re.search(r"^\s*Sort\b", output, re.MULTILINE) for output in outputs),
        "index_scan_present": "Index Scan" in "".join(outputs) or "Index Only Scan" in "".join(outputs),
        "last_plan": outputs[-1].rstrip(),
    }


def main() -> int:
    start_postgres()
    results = []
    try:
        pg_version = run(["docker", "exec", PG_CONTAINER, "postgres", "--version"]).stdout.strip()
        for rows in SCALES:
            print(f"scaling: building {rows} rows")
            build_table(rows)
            no_index = measure_variant("no-index")
            pg_exec(
                "CREATE INDEX scaling_employees_department_salary_idx "
                "ON scaling_employees (department, salary DESC, employee);\n"
                "ANALYZE scaling_employees;"
            )
            indexed = measure_variant("indexed")
            receipt = (
                f"-- no-index last plan\n{no_index['last_plan']}\n\n"
                f"-- indexed last plan\n{indexed['last_plan']}\n"
            )
            RESULTS.mkdir(parents=True, exist_ok=True)
            (RESULTS / f"postgresql-{rows // 1000}k-plans.txt").write_text(
                receipt, encoding="utf-8", newline="\n"
            )
            for variant in (no_index, indexed):
                variant.pop("last_plan")
            speedup = round(no_index["median_ms"] / indexed["median_ms"], 2) if indexed["median_ms"] else None
            results.append(
                {
                    "table_rows": rows,
                    "department_rows": rows // 20,
                    "no_index": no_index,
                    "indexed": indexed,
                    "speedup": speedup,
                }
            )
            print(
                f"scaling: {rows} rows -> no-index {no_index['median_ms']} ms, "
                f"indexed {indexed['median_ms']} ms ({speedup}x)"
            )
    finally:
        docker_remove(PG_CONTAINER)

    write_json(
        RESULTS / "scaling.json",
        {
            "measured_at": MEASURED_DATE,
            "engine": pg_version,
            "hardware": hardware_info(),
            "methodology": (
                "Median server-side Execution Time of 5 EXPLAIN (ANALYZE, BUFFERS) runs after 2 warmups; "
                "same generated distribution as the main benchmark (20 departments, dept_01 = 5% of rows); "
                "table rebuilt per scale; index created after the no-index measurement."
            ),
            "warmups": WARMUPS,
            "runs_per_variant": RUNS,
            "results": results,
        },
    )
    with (RESULTS / "scaling.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(
            ["table_rows", "department_rows", "no_index_median_ms", "indexed_median_ms", "speedup"]
        )
        for row in results:
            writer.writerow(
                [
                    row["table_rows"],
                    row["department_rows"],
                    row["no_index"]["median_ms"],
                    row["indexed"]["median_ms"],
                    row["speedup"],
                ]
            )
    print("scaling: wrote results/scaling/scaling.json and scaling.csv")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
