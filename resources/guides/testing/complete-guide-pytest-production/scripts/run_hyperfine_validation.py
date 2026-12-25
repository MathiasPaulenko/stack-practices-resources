"""Validate the headline scaling rows with hyperfine and export its JSON artifact."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def command_for(target: str, extra: str = "") -> str:
    suffix = f" {extra}" if extra else ""
    return f'"{sys.executable}" -m pytest generated/{target} -q -p no:cacheprovider -p xdist -p pytest_cov --tb=short{suffix}'


def run_validation(root: Path = ROOT, runs: int = 3) -> Path:
    if shutil.which("hyperfine") is None:
        raise RuntimeError("hyperfine is required for the validation artifact")
    output = root / "data" / "hyperfine-scaling.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    commands = [
        command_for("unit"),
        command_for("unit", "-n 4 --dist=load"),
        command_for("io"),
        command_for("io", "-n 4 --dist=load"),
        command_for("io", "-n 4 --dist=loadscope"),
        command_for("setup-heavy"),
        command_for("setup-heavy", "-n 4 --dist=load"),
    ]
    env = os.environ.copy()
    env["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    subprocess.run(
        ["hyperfine", "--runs", str(runs), "--warmup", "1", "--export-json", str(output), *commands],
        cwd=root,
        check=True,
        env=env,
    )
    payload = json.loads(output.read_text(encoding="utf-8"))
    payload.get("metadata", {}).pop("start_time", None)
    output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return output


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=3)
    args = parser.parse_args()
    print(run_validation(runs=args.runs))


if __name__ == "__main__":
    main()
