#!/usr/bin/env python3
"""Compile and run the companion examples with zero external dependencies."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERIFY_CLASSES = ROOT / ".build" / "verify-classes"


def binary(home: str | None, name: str) -> str:
    if home:
        suffix = ".exe" if os.name == "nt" else ""
        candidate = Path(home) / "bin" / f"{name}{suffix}"
        if candidate.exists():
            return str(candidate)
        raise SystemExit(f"{name} not found under {home}")
    found = shutil.which(name)
    if not found:
        raise SystemExit(f"{name} not found on PATH")
    return found


def run(command: list[str], timeout: int = 30) -> str:
    result = subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stdout)
        sys.stderr.write(result.stderr)
        raise SystemExit(f"command failed ({result.returncode}): {' '.join(command)}")
    return result.stdout


def expect(output: str, needle: str, label: str) -> None:
    if needle not in output:
        raise SystemExit(f"{label} output missing {needle!r}:\n{output}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--jdk-home", default=os.environ.get("JDK21_HOME"))
    args = parser.parse_args()

    javac = binary(args.jdk_home, "javac")
    java = binary(args.jdk_home, "java")
    VERIFY_CLASSES.mkdir(parents=True, exist_ok=True)

    sources = sorted(
        str(path)
        for folder in ("src", "examples", "tests")
        for path in (ROOT / folder).glob("*.java")
    )
    run([javac, "-encoding", "UTF-8", "-d", str(VERIFY_CLASSES), *sources], timeout=60)

    expectations = {
        "BoundedExecutorExample": "completed=100",
        "LockOrderingExample": "transfers completed in a stable lock order",
        "TimeoutCancellationExample": "worker finished later: true",
        "ExecutorExamples": "executor-examples-ok",
        "CircuitBreaker": "circuit-breaker-invariants-ok",
        "ConcurrencyTest": "concurrency-invariants-ok",
    }
    for class_name, needle in expectations.items():
        output = run([java, "-cp", str(VERIFY_CLASSES), class_name], timeout=30)
        expect(output, needle, class_name)
        if class_name == "BoundedExecutorExample":
            match = re.search(
                r"completed=(\d+) callerRuns=(\d+) largestPool=(\d+) maxQueueObserved=(\d+)",
                output,
            )
            if not match:
                raise SystemExit(f"bounded executor output is not parseable:\n{output}")
            completed, caller_runs, largest_pool, max_queue = (int(part) for part in match.groups())
            if completed != 100 or caller_runs <= 0 or largest_pool != 8 or not 0 < max_queue <= 32:
                raise SystemExit(
                    "bounded executor did not exercise the documented admission boundary: " + output.strip()
                )

    print("examples verified")


if __name__ == "__main__":
    main()
