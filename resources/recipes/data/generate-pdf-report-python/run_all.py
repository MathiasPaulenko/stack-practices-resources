"""Regenerate the dataset, PDFs, verification, failure evidence, and benchmark artifacts."""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def run_step(script: str) -> None:
    print(f"==> {script}")
    subprocess.run([sys.executable, str(ROOT / script)], cwd=ROOT, check=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--skip-benchmark", action="store_true")
    args = parser.parse_args()

    steps = [
        "data/generate_fixture.py",
        "generate_report_fpdf2.py",
        "generate_report_reportlab.py",
        "verify_pdfs.py",
        "failure_modes.py",
        "render_proof.py",
        "render_invoice_proof.py",
        "plot_benchmark.py",
    ]
    if not args.skip_benchmark:
        steps.append("benchmark.py")

    for script in steps:
        run_step(script)


if __name__ == "__main__":
    main()
