"""Regenerate every versioned artifact: fixtures, outputs, benchmark data.

Run order matters: fixtures first, then the transcripts that depend on
them. The benchmark is the slow step (a couple of minutes); skip it with
``--no-benchmark`` when only the examples changed.
"""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable


def run(script: str, *args: str) -> None:
    print(f"== {script}")
    subprocess.run([PY, str(ROOT / "scripts" / script), *args], check=True, cwd=ROOT)


def capture(example: str, out_name: str) -> None:
    result = subprocess.run(
        [PY, str(ROOT / "examples" / example)],
        capture_output=True,
        text=True,
        cwd=ROOT / "examples",
    )
    output = result.stdout if result.returncode == 0 else result.stdout + result.stderr
    target = ROOT / "results" / out_name
    target.write_text(output, encoding="utf-8")
    print(f"captured {example} -> results/{out_name} ({len(output.splitlines())} lines)")


def main() -> None:
    no_benchmark = "--no-benchmark" in sys.argv
    run("make_fixtures.py")
    capture("validate_batch.py", "validate-batch-output.txt")
    capture("failure_report.py", "failure-report.txt")
    capture("pipeline_gate.py", "pipeline-gate-output.txt")
    capture("polars_validation.py", "polars-output.txt")
    capture("polars_lazyframe_trap.py", "polars-lazyframe-trap-output.txt")
    capture("hypothesis_check.py", "hypothesis-output.txt")
    if not no_benchmark:
        run("run_benchmarks.py")
    run("make_charts.py")


if __name__ == "__main__":
    main()
