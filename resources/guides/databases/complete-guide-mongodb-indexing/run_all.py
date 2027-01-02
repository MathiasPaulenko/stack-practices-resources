"""Run the MongoDB indexing lab, render evidence, and execute the output oracles."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import make_charts
import summarize_outputs
from mongodb_lab import run_lab

ROOT = Path(__file__).resolve().parent


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--documents", type=int, default=100_000, help="insert documents per write benchmark round")
    parser.add_argument("--rounds", type=int, default=5, help="rounds per write benchmark configuration")
    parser.add_argument("--skip-tests", action="store_true", help="only regenerate lab outputs and charts")
    parser.add_argument("--skip-ttl", action="store_true", help="skip the TTL deletion experiment for faster iteration")
    parser.add_argument("--skip-write-benchmark", action="store_true", help="reuse existing write-cost outputs instead of re-measuring")
    args = parser.parse_args()

    result = run_lab(
        write_benchmark_documents=args.documents,
        rounds=args.rounds,
        include_ttl=not args.skip_ttl,
        include_write_benchmark=not args.skip_write_benchmark,
    )
    print("lab completed")
    for line in result["log"]:
        print(f"  {line}")

    make_charts.main()
    summarize_outputs.main()
    print("evidence artifacts written")

    if args.skip_tests:
        return 0

    completed = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q"],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )
    print(completed.stdout, end="")
    if completed.stderr:
        print(completed.stderr, end="", file=sys.stderr)
    if completed.returncode != 0:
        return completed.returncode
    print("all steps passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
