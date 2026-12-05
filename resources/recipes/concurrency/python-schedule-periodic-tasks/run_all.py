from __future__ import annotations

import platform
import shutil
from importlib.metadata import version
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import apscheduler
import sqlalchemy

from lab_common import OUTPUT_DIR, ROOT, write_json

EXPERIMENTS = [
    "overlap_experiment.py",
    "misfire_experiment.py",
    "duplicate_processes_experiment.py",
    "restart_safety_experiment.py",
]


def run_script(script: str) -> None:
    command = [sys.executable, str(ROOT / script)]
    if script in {"misfire_experiment.py", "duplicate_processes_experiment.py"}:
        command.append("run")
    subprocess.run(command, cwd=ROOT, check=True)


def main() -> None:
    if OUTPUT_DIR.exists():
        shutil.rmtree(OUTPUT_DIR)
    OUTPUT_DIR.mkdir(parents=True)

    for script in EXPERIMENTS:
        print(f"running {script}")
        run_script(script)

    metadata = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "apscheduler_version": apscheduler.__version__,
        "sqlalchemy_version": sqlalchemy.__version__,
        "flask_version": version("flask"),
        "experiments": EXPERIMENTS,
    }
    write_json(OUTPUT_DIR / "experiment-metadata.json", metadata)
    print("wrote outputs/experiment-metadata.json")


if __name__ == "__main__":
    main()
