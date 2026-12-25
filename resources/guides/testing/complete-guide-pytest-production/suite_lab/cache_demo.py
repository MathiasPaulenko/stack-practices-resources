"""Demonstrate pytest's last-failed cache with a tiny isolated suite."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from suite_lab.pytest_env import isolated_pytest_env

ROOT = Path(__file__).resolve().parents[1]

TEST_MODULE = '''from __future__ import annotations

import os


def test_fast_contract() -> None:
    assert True


FIXED_VALUE = os.environ.get("PYTEST_CACHE_DEMO_FIXED")


def test_repaired_contract() -> None:
    assert FIXED_VALUE == "1"
'''


def run_pytest(workdir: Path, args: list[str], fixed: bool) -> subprocess.CompletedProcess[str]:
    env = isolated_pytest_env()
    if fixed:
        env["PYTEST_CACHE_DEMO_FIXED"] = "1"
    else:
        env.pop("PYTEST_CACHE_DEMO_FIXED", None)
    return subprocess.run(
        [sys.executable, "-m", "pytest", *args],
        cwd=workdir,
        env=env,
        text=True,
        capture_output=True,
        timeout=30,
        check=False,
    )


def count_pattern(pattern: str, output: str) -> int:
    match = re.search(pattern, output)
    return int(match.group(1)) if match else 0


def run_cache_demo(root: Path = ROOT) -> dict[str, int | str]:
    workdir = root / ".cache-demo-work"
    shutil.rmtree(workdir, ignore_errors=True)
    workdir.mkdir(parents=True)
    (workdir / "test_cache_demo.py").write_text(TEST_MODULE, encoding="utf-8")

    initial = run_pytest(workdir, ["-v", "--tb=short"], fixed=False)
    lastfailed = run_pytest(workdir, ["-v", "--lf", "--tb=short"], fixed=True)

    output_dir = root / "data" / "cache"
    shutil.rmtree(output_dir, ignore_errors=True)
    output_dir.mkdir(parents=True)
    (output_dir / "initial-run.txt").write_text(initial.stdout + "\n" + initial.stderr, encoding="utf-8")
    (output_dir / "lastfailed-run.txt").write_text(lastfailed.stdout + "\n" + lastfailed.stderr, encoding="utf-8")

    combined = lastfailed.stdout + "\n" + lastfailed.stderr
    summary: dict[str, int | str] = {
        "initial_returncode": initial.returncode,
        "lastfailed_returncode": lastfailed.returncode,
        "lastfailed_selected": combined.count("test_repaired_contract"),
        "lastfailed_deselected": 0 if "test_fast_contract" not in combined else 1,
        "initial_artifact": "data/cache/initial-run.txt",
        "lastfailed_artifact": "data/cache/lastfailed-run.txt",
    }
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    shutil.rmtree(workdir, ignore_errors=True)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    print(json.dumps(run_cache_demo(args.root), sort_keys=True))


if __name__ == "__main__":
    main()
