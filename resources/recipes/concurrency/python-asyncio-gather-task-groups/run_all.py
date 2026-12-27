"""Canonical run: measurement lab, charts, then the test suite."""

from __future__ import annotations

import subprocess
import sys


def run(step: str, command: list[str]) -> None:
    print(f"== {step}")
    proc = subprocess.run(command)
    if proc.returncode != 0:
        sys.exit(f"{step} failed with exit code {proc.returncode}")


if __name__ == "__main__":
    run("fanout_lab.py (measurements + cross-version probe)", [sys.executable, "fanout_lab.py"])
    run("make_charts.py (timeline SVGs)", [sys.executable, "make_charts.py"])
    run("pytest", [sys.executable, "-m", "pytest", "tests/", "-q"])
    print("all steps passed")
