"""Run the visitor-versus-union compiler experiment.

The unpatched case is intentionally broken: it adds a Sub node type without
updating the existing operations. TypeScript's error locations are the data.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
OUTPUTS.mkdir(exist_ok=True)

NPX = "npx.cmd" if os.name == "nt" else "npx"
TSC_ARGS = [
    "tsc",
    "--noEmit",
    "--strict",
    "--target",
    "ES2022",
    "--pretty",
    "false",
]

CASES = ("baseline", "add-node-unpatched", "add-node-patched")
STYLES = ("classic", "union")


def run_command(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        cwd=ROOT,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
    )


def typecheck(path: Path) -> dict[str, object]:
    result = run_command([NPX, *TSC_ARGS, str(path.relative_to(ROOT))])
    output = result.stdout.strip()
    error_lines = [line for line in output.splitlines() if "error TS" in line]
    return {
        "file": str(path.relative_to(ROOT)).replace("\\", "/"),
        "returncode": result.returncode,
        "error_count": len(error_lines),
        "output": output,
    }


def main() -> int:
    version = run_command([NPX, "tsc", "--version"]).stdout.strip()
    results: dict[str, dict[str, object]] = {}

    for case in CASES:
        results[case] = {}
        for style in STYLES:
            source = ROOT / "experiment" / case / f"{style}.ts"
            check = typecheck(source)
            results[case][style] = check
            output_name = f"{case}-{style}-tsc.txt"
            (OUTPUTS / output_name).write_text(check["output"] + "\n", encoding="utf-8")

    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "typescript_version": version,
        "method": "tsc --noEmit --strict --target ES2022 --pretty false, one file per style and case",
        "results": {
            case: {
                style: {
                    "returncode": results[case][style]["returncode"],
                    "error_count": results[case][style]["error_count"],
                    "output_file": f"outputs/{case}-{style}-tsc.txt",
                }
                for style in STYLES
            }
            for case in CASES
        },
    }
    (OUTPUTS / "experiment-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )

    lines = [
        f"TypeScript: {version}",
        "",
        "| Case | classic Visitor errors | discriminated union errors |",
        "|---|---:|---:|",
    ]
    for case in CASES:
        classic_errors = results[case]["classic"]["error_count"]
        union_errors = results[case]["union"]["error_count"]
        lines.append(f"| {case} | {classic_errors} | {union_errors} |")
    lines.extend(
        [
            "",
            "The unpatched case adds a Sub node without updating the three existing operations.",
            "Both styles fail at compile time; the useful difference is where the errors land.",
        ]
    )
    (OUTPUTS / "experiment-summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    failed = []
    for case in CASES:
        expected_failure = case == "add-node-unpatched"
        for style in STYLES:
            errors = int(results[case][style]["error_count"])
            if expected_failure and errors == 0:
                failed.append(f"{case}/{style} unexpectedly compiled")
            if not expected_failure and errors != 0:
                failed.append(f"{case}/{style} produced {errors} unexpected errors")

    print("\n".join(lines))
    if failed:
        print("Experiment validation failed: " + "; ".join(failed), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
