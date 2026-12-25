"""Capture real xdist collisions and the worker-namespaced fix."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

from suite_lab.pytest_env import isolated_pytest_env

ROOT = Path(__file__).resolve().parents[1]


def run_capture(root: Path, target: str, artifact: Path) -> dict:
    command = [
        sys.executable,
        "-m",
        "pytest",
        target,
        "-q",
        "-n",
        "2",
        "--dist=load",
        "-p",
        "xdist",
        "--tb=short",
    ]
    env = isolated_pytest_env()
    env["PYTHONPATH"] = str(root) + os.pathsep + env.get("PYTHONPATH", "")
    completed = subprocess.run(
        command,
        cwd=root,
        env=env,
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
    )
    artifact.parent.mkdir(parents=True, exist_ok=True)
    artifact.write_text(
        "$ " + " ".join(command) + "\n\n" + completed.stdout + "\n" + completed.stderr,
        encoding="utf-8",
    )
    return {
        "command": " ".join(command),
        "returncode": completed.returncode,
        "artifact": str(artifact.relative_to(root)),
    }


def clean_shared_artifacts(root: Path) -> None:
    shared = root / "generated" / "collision" / "shared"
    for name in ("shared-suite.sqlite3", "shared-worker.lock"):
        (shared / name).unlink(missing_ok=True)


def run_collision_demos(root: Path = ROOT) -> dict[str, dict]:
    clean_shared_artifacts(root)
    output_dir = root / "data" / "collisions"
    shutil.rmtree(output_dir, ignore_errors=True)
    shared = run_capture(root, "generated/collision/shared", output_dir / "shared-xdist.txt")
    clean_shared_artifacts(root)
    safe = run_capture(root, "generated/collision/safe", output_dir / "safe-xdist.txt")
    summary = {"shared": shared, "safe": safe}
    (output_dir / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    summary = run_collision_demos(args.root)
    print(json.dumps({key: value["returncode"] for key, value in summary.items()}, sort_keys=True))


if __name__ == "__main__":
    main()
