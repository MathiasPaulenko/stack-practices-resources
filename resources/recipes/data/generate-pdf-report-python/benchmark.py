"""Measure the report generators and the 100-invoice batch workload with hyperfine."""

from __future__ import annotations

import csv
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

import fpdf
import matplotlib
import pandas as pd
import reportlab

from batch_invoices import generate_batch

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "output"
BENCH_DIR = OUTPUT_DIR / "bench"
BATCH_COUNT = 100


def command_string(*parts: object) -> str:
    return " ".join(str(part).replace("\\", "/") for part in parts)


def line_count(path: Path) -> int:
    return len(path.read_text(encoding="utf-8").splitlines())


def run_hyperfine() -> None:
    if shutil.which("hyperfine") is None:
        raise RuntimeError("hyperfine is required to run benchmark.py")

    BENCH_DIR.mkdir(parents=True, exist_ok=True)
    python = Path(sys.executable)
    commands = {
        "single report - fpdf2": command_string(
            python, ROOT / "generate_report_fpdf2.py", "--output", BENCH_DIR / "single_fpdf2.pdf"
        ),
        "single report - reportlab": command_string(
            python, ROOT / "generate_report_reportlab.py", "--output", BENCH_DIR / "single_reportlab.pdf"
        ),
        "100 invoices - fpdf2": command_string(
            python, ROOT / "batch_invoices.py", "--engine", "fpdf2", "--count", BATCH_COUNT
        ),
        "100 invoices - reportlab": command_string(
            python, ROOT / "batch_invoices.py", "--engine", "reportlab", "--count", BATCH_COUNT
        ),
    }

    hyperfine_command = [
        "hyperfine",
        "--warmup",
        "2",
        "--min-runs",
        "10",
        "--export-json",
        str(OUTPUT_DIR / "hyperfine-raw.json"),
        "--export-csv",
        str(OUTPUT_DIR / "hyperfine-raw.csv"),
    ]
    for name, command in commands.items():
        hyperfine_command.extend(["--command-name", name, command])

    subprocess.run(hyperfine_command, cwd=ROOT, check=True)


def measure_batch_sizes() -> dict[str, int]:
    sizes = {}
    for engine in ["fpdf2", "reportlab"]:
        with tempfile.TemporaryDirectory(prefix="pdf-batch-size-") as temporary:
            _, total_bytes = generate_batch(engine, BATCH_COUNT, Path(temporary))
            sizes[engine] = total_bytes
    return sizes


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    run_hyperfine()
    raw = json.loads((OUTPUT_DIR / "hyperfine-raw.json").read_text(encoding="utf-8"))
    batch_sizes = measure_batch_sizes()

    artifact_lines = {
        "fpdf2": line_count(ROOT / "generate_report_fpdf2.py"),
        "reportlab": line_count(ROOT / "generate_report_reportlab.py"),
    }
    canonical_pdf_bytes = {
        "fpdf2": (OUTPUT_DIR / "fpdf2_report.pdf").stat().st_size,
        "reportlab": (OUTPUT_DIR / "reportlab_report.pdf").stat().st_size,
    }

    rows = []
    for result in raw["results"]:
        name = result.get("name", result["command"])
        workload, engine = name.rsplit(" - ", 1)
        summary = result["summary"]["time_wall_clock"]
        times = [measurement["time_wall_clock"]["value"] for measurement in result.get("measurements", [])]
        row = {
            "workload": workload,
            "engine": engine,
            "mean_seconds": round(summary["mean"], 4),
            "median_seconds": round(summary["median"], 4),
            "stddev_seconds": round(summary.get("stddev") or 0, 4),
            "min_seconds": round(summary["min"], 4),
            "max_seconds": round(summary["max"], 4),
            "runs": len(times) or int(summary["count"]),
            "artifact_lines": artifact_lines[engine] if workload == "single report" else "",
            "pdf_bytes": canonical_pdf_bytes[engine] if workload == "single report" else "",
            "invoices": BATCH_COUNT if workload == "100 invoices" else "",
            "aggregate_pdf_bytes": batch_sizes[engine] if workload == "100 invoices" else "",
        }
        rows.append(row)

    payload = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "method": "end-to-end CLI process time measured by hyperfine; Python startup and imports are included",
        "environment": {
            "python": sys.version.split()[0],
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": os.environ.get("PROCESSOR_IDENTIFIER", platform.processor()),
            "fpdf2": fpdf.__version__,
            "reportlab": reportlab.Version,
            "pandas": pd.__version__,
            "matplotlib": matplotlib.__version__,
        },
        "results": rows,
    }

    (OUTPUT_DIR / "results.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    with (OUTPUT_DIR / "results.csv").open("w", newline="", encoding="utf-8") as csvfile:
        writer = csv.DictWriter(csvfile, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    for row in rows:
        print(
            f"{row['workload']} {row['engine']}: median={row['median_seconds']}s "
            f"mean={row['mean_seconds']}s runs={row['runs']}"
        )
    print(f"results_json=output/results.json results_csv=output/results.csv")

    shutil.rmtree(BENCH_DIR, ignore_errors=True)


if __name__ == "__main__":
    main()
