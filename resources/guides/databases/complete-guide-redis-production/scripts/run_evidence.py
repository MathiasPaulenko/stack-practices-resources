#!/usr/bin/env python3
"""Run the complete evidence pipeline for the Redis production guide."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(step):
    print(f"== {step[0]} ==")
    subprocess.run([sys.executable, *step], cwd=ROOT, check=True)


def main():
    run(["scripts/redis_lab.py", "all", "--persistence-runs", "3", "--failover-runs", "3"])
    run(["scripts/cluster_drill.py"])
    run(["scripts/capacity_plan.py"])
    run(["scripts/render_charts.py"])
    print("evidence pipeline complete")


if __name__ == "__main__":
    main()
