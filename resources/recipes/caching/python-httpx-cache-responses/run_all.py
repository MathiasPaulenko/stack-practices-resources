"""Canonical run: measurement lab, executable examples, then the test suite."""

from __future__ import annotations

import subprocess
import sys


def run(step: str, command: list[str]) -> None:
    print(f"== {step}", flush=True)
    proc = subprocess.run(command)
    if proc.returncode != 0:
        sys.exit(f"{step} failed with exit code {proc.returncode}")


if __name__ == "__main__":
    run("cache_lab.py (measured matrix)", [sys.executable, "cache_lab.py"])
    run("make_charts.py (localized SVG evidence)", [sys.executable, "make_charts.py"])
    run("example_sync.py", [sys.executable, "example_sync.py"])
    run("example_async.py", [sys.executable, "example_async.py"])
    run("example_replay.py", [sys.executable, "example_replay.py"])
    run("example_overrides.py", [sys.executable, "example_overrides.py"])
    run("example_memory.py", [sys.executable, "example_memory.py"])
    run("example_httpx_cache_delete.py", [sys.executable, "example_httpx_cache_delete.py"])
    run("pytest", [sys.executable, "-m", "pytest", "tests/", "-q"])
    print("all steps passed")
