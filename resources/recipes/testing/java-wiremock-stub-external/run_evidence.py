#!/usr/bin/env python3
"""Run the WireMock harness and distill the evidence used by the recipe."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
EVIDENCE = RESULTS / "evidence"


def maven_command() -> tuple[list[str], str]:
    executable = "mvnw.cmd" if os.name == "nt" else "./mvnw"
    return [str(ROOT / executable), "test"], f"{executable} test"


def surefire_totals() -> tuple[int, int, int, int, list[str]]:
    reports = sorted((ROOT / "target" / "surefire-reports").glob("*.txt"))
    tests = failures = errors = skipped = 0
    lines: list[str] = []
    pattern = re.compile(r"Tests run: (\d+), Failures: (\d+), Errors: (\d+), Skipped: (\d+)")
    for report in reports:
        text = report.read_text(encoding="utf-8", errors="replace")
        match = pattern.search(text)
        if not match:
            continue
        class_tests, class_failures, class_errors, class_skipped = map(int, match.groups())
        tests += class_tests
        failures += class_failures
        errors += class_errors
        skipped += class_skipped
        lines.append(f"{report.stem}: tests={class_tests}, failures={class_failures}, errors={class_errors}, skipped={class_skipped}")
    return tests, failures, errors, skipped, lines


def main() -> int:
    command, display_command = maven_command()
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    tests, failures, errors, skipped, report_lines = surefire_totals()

    java_version = "unknown"
    matrix_path = RESULTS / "failure-matrix.json"
    if matrix_path.exists():
        matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
        java_version = matrix["methodology"]["javaVersion"]

    transcript = [
        "Command: " + display_command,
        "WireMock: 3.13.2",
        "JUnit Jupiter: 5.12.2",
        "Maven Surefire: 3.5.3",
        f"Java: {java_version}",
        f"Tests run: {tests}, Failures: {failures}, Errors: {errors}, Skipped: {skipped}",
        *report_lines,
        "",
    ]
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    (EVIDENCE / "mvn-test.txt").write_text("\n".join(transcript), encoding="utf-8", newline="\n")

    if completed.returncode != 0:
        sys.stdout.write(completed.stdout)
        sys.stderr.write(completed.stderr)
        return completed.returncode

    required = [
        RESULTS / "failure-matrix.json",
        EVIDENCE / "near-miss.txt",
        EVIDENCE / "stateful-sequence.txt",
        EVIDENCE / "templating-proof.txt",
        EVIDENCE / "mvn-test.txt",
    ]
    missing = [str(path.relative_to(ROOT)) for path in required if not path.exists()]
    if missing:
        print("missing evidence files: " + ", ".join(missing))
        return 1

    print(f"wiremock evidence: {tests} tests green; {len(report_lines)} test classes; evidence files refreshed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
