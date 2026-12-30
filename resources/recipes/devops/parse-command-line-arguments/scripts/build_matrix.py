#!/usr/bin/env python3
"""Derive the behavior matrix published by the recipe from measured runs."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

USAGE_ERROR_CASES = ["invalid_count", "zero_count", "unknown_option", "missing_input", "extra_operand"]


def main() -> int:
    payload = json.loads((RESULTS / "runs.json").read_text(encoding="utf-8"))
    behavior_runs = [run for run in payload["runs"] if run.get("kind", "cli-behavior") == "cli-behavior"]
    by_key = {(run["runtime"], run["case"]): run for run in behavior_runs}
    runtimes = sorted({run["runtime"] for run in behavior_runs})

    rows = {}
    for runtime in runtimes:
        def get(case: str) -> dict:
            return by_key[(runtime, case)]

        usage_errors = {case: get(case) for case in USAGE_ERROR_CASES}
        rows[runtime] = {
            "label": get("happy_convert")["runtimeLabel"],
            "happyExit": get("happy_convert")["exitCode"],
            "stdinStdoutExit": get("stdin_stdout")["exitCode"],
            "doubleDashExit": get("double_dash")["exitCode"],
            "helpExit": get("root_help")["exitCode"],
            "versionExit": get("version")["exitCode"],
            "usageErrorExitCodes": {case: run["exitCode"] for case, run in usage_errors.items()},
            "parseErrorsKeepStdoutEmpty": all(run["stdout"] == "" for run in usage_errors.values()),
            "usageErrorsShowUsage": all(("usage:" in run["stderr"].lower()) for run in usage_errors.values()),
            "typedErrorNamesBadValue": "nope" in get("invalid_count")["stderr"],
            "businessErrorExit": get("strict_reject")["exitCode"],
            "missingFileExit": get("missing_file")["exitCode"],
            "strictRejectionUsesStderr": get("strict_reject")["stdout"] == "" and "trailing whitespace" in get("strict_reject")["stderr"],
        }

    matrix = {
        "generatedFrom": "results/runs.json",
        "runCount": len(behavior_runs),
        "versions": payload["versions"],
        "rows": rows,
    }
    (RESULTS / "matrix.json").write_text(json.dumps(matrix, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote matrix for {len(rows)} runtimes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
