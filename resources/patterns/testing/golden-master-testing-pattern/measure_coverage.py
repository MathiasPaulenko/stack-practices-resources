"""Measure line and branch coverage of the fixed corpus against the reference implementation."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
DATA_FILE = ROOT / "outputs" / ".coverage"
JSON_FILE = ROOT / "outputs" / "coverage-raw.json"
SUMMARY_FILE = ROOT / "outputs" / "coverage-summary.json"


def run(command: list[str]) -> None:
    completed = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, check=False)
    if completed.returncode != 0:
        raise RuntimeError(completed.stderr or completed.stdout)


def main() -> int:
    (ROOT / "outputs").mkdir(exist_ok=True)
    for path in (DATA_FILE, JSON_FILE):
        path.unlink(missing_ok=True)

    env = os.environ.copy()
    run([
        sys.executable,
        "-m",
        "coverage",
        "run",
        "--branch",
        "--source=refactored_report",
        f"--data-file={DATA_FILE}",
        "coverage_target.py",
    ])
    run([
        sys.executable,
        "-m",
        "coverage",
        "json",
        f"--data-file={DATA_FILE}",
        f"-o{JSON_FILE}",
    ])

    raw = json.loads(JSON_FILE.read_text(encoding="utf-8"))
    totals = raw["totals"]
    file_summary = raw["files"]["refactored_report.py"]["summary"]
    summary = {
        "methodology": {
            "measuredAt": "2026-12-29",
            "coverageVersion": raw.get("meta", {}).get("version", "unknown"),
            "caseCount": 240,
            "scope": "refactored_report.py exercised through render_report for every corpus case; branch coverage enabled",
        },
        "linePct": totals.get("percent_statements_covered", totals["percent_covered"]),
        "branchPct": file_summary.get("percent_branches_covered", totals.get("percent_branches_covered", 0)),
        "coveredLines": totals["covered_lines"],
        "missingLines": totals["missing_lines"],
        "coveredBranches": totals.get("covered_branches", 0),
        "missingBranches": totals.get("missing_branches", 0),
        "missingLineNumbers": raw["files"]["refactored_report.py"]["missing_lines"],
        "missingBranchLines": raw["files"]["refactored_report.py"].get("missing_branches", []),
        "functionBranches": {
            name: {
                "coveredBranches": data["summary"].get("covered_branches", 0),
                "missingBranches": data["summary"].get("missing_branches", 0),
                "branchPct": data["summary"].get("percent_branches_covered", 100.0),
            }
            for name, data in raw["files"]["refactored_report.py"].get("functions", {}).items()
            if name in {"calculate_cents", "render_report"}
        },
    }
    SUMMARY_FILE.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    DATA_FILE.unlink(missing_ok=True)
    JSON_FILE.unlink(missing_ok=True)
    print(f"line coverage {summary['linePct']:.2f}%, branches missing {summary['missingBranches']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
