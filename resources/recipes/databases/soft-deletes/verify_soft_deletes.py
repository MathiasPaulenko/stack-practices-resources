"""Run the complete soft-delete companion lab.

The compose services are disposable. This script resets only the lab database in
this directory, runs the three ORM harnesses and the constraint/restore/purge
experiments, then validates that all expected evidence files exist.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def run(args: list[str], check: bool = True) -> subprocess.CompletedProcess[str]:
    print("$ " + " ".join(args), flush=True)
    result = subprocess.run(args, cwd=ROOT, text=True, check=False)
    if check and result.returncode != 0:
        raise SystemExit(result.returncode)
    return result


def compose_input(args: list[str], input_text: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["docker", "compose", *args],
        cwd=ROOT,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )


def reset_postgres() -> None:
    schema = (ROOT / "sql/schema_postgres.sql").read_text(encoding="utf-8")
    result = compose_input([
        "exec", "-T", "postgres", "psql",
        "-U", "demo", "-d", "soft_deletes_demo", "-v", "ON_ERROR_STOP=1",
    ], schema)
    if result.returncode != 0:
        print(result.stdout)
        print(result.stderr)
        raise SystemExit(result.returncode)


def validate_json_outputs() -> None:
    failures = []
    for name in ("orm_python.json", "orm_javascript.json", "orm_java.json"):
        data = json.loads((RESULTS / name).read_text(encoding="utf-8"))
        for key in ("select_filter_passed", "relationship_filter_passed", "escape_hatch_passed", "raw_sql_bypassed", "hard_delete_observed", "actor_recorded"):
            if not data.get(key):
                failures.append(f"{name}:{key}")

    restore_purge = json.loads((RESULTS / "restore-purge.json").read_text(encoding="utf-8"))
    if not restore_purge["restore"]["passed"]:
        failures.append("restore probe")
    if not restore_purge["purge"]["passed"]:
        failures.append("purge probe")

    required_files = [
        "orm-comparison.md",
        "orm-comparison.csv",
        "orm-sql-excerpts.md",
        "unique-constraints.md",
        "unique-constraints.json",
        "unique-constraints-errors.txt",
        "restore-output.txt",
        "purge-output.txt",
    ]
    for filename in required_files:
        if not (RESULTS / filename).exists():
            failures.append(f"missing {filename}")

    if failures:
        raise SystemExit("evidence validation failed: " + ", ".join(failures))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep-up", action="store_true", help="leave compose services running")
    args = parser.parse_args()

    RESULTS.mkdir(exist_ok=True)
    try:
        run(["docker", "compose", "down", "--remove-orphans"], check=False)
        run(["docker", "compose", "up", "-d", "--wait", "postgres", "mysql"])
        run(["docker", "compose", "build", "python-lab", "javascript-lab", "java-lab"])

        reset_postgres()
        run(["docker", "compose", "run", "--rm", "-T", "python-lab"])

        reset_postgres()
        run(["docker", "compose", "run", "--rm", "-T", "javascript-lab"])

        reset_postgres()
        run(["docker", "compose", "run", "--rm", "-T", "java-lab"])

        run([sys.executable, "experiments/unique_constraints.py"])
        run([sys.executable, "experiments/restore_purge.py"])
        run([sys.executable, "render_evidence.py"])
        validate_json_outputs()
        print("soft-delete companion verification: PASS")
    finally:
        if not args.keep_up:
            run(["docker", "compose", "down", "--remove-orphans"], check=False)


if __name__ == "__main__":
    main()
