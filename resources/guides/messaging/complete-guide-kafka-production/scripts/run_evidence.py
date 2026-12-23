#!/usr/bin/env python3
"""Run the complete evidence pipeline for the Kafka production guide."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(step):
    print(f"== {step[0]} ==")
    subprocess.run([sys.executable, *step], cwd=ROOT, check=True)


def main():
    run(["scripts/kafka_lab.py", "core", "--failover-runs", "3"])
    run(["scripts/security_verification.py"])
    run(["scripts/capacity_plan.py"])
    run(["scripts/render_charts.py"])
    print("evidence pipeline complete")


if __name__ == "__main__":
    main()
