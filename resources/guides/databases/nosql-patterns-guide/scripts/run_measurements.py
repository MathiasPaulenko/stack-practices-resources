#!/usr/bin/env python3
"""Run the complete local measurement suite."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(script):
    print(f"\n==> {script}")
    subprocess.run([sys.executable, str(ROOT / "scripts" / script)], check=True, cwd=ROOT)


def main():
    run("measure_mongo_embedding.py")
    run("measure_mongo_read_shapes.py")
    run("measure_redis_memory.py")
    run("generate_charts.py")


if __name__ == "__main__":
    main()
