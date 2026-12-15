"""Run the local workbook benchmark matrix with external RSS sampling."""

import argparse
import json
import platform
import statistics
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from importlib.metadata import version as package_version
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
WORK = ROOT / "scratch" / "benchmark"
RESULTS = ROOT / "results"

OPERATIONS = [
    "pandas-openpyxl-read",
    "pandas-calamine-read",
    "openpyxl-normal-read",
    "openpyxl-readonly-read",
    "pandas-openpyxl-write",
    "openpyxl-normal-write",
    "openpyxl-writeonly-write",
    "xlsxwriter-write",
    "xlsxwriter-constant-memory-write",
]


def sample_memory(process: psutil.Process, samples: list[int], stop: threading.Event) -> None:
    while not stop.is_set():
        try:
            total = process.memory_info().rss
            for child in process.children(recursive=True):
                try:
                    total += child.memory_info().rss
                except psutil.Error:
                    pass
            samples.append(total)
        except psutil.Error:
            pass
        stop.wait(0.005)


def run_timed(command: list[str], cwd: Path) -> dict:
    started = time.perf_counter()
    process = subprocess.Popen(
        command,
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    ps_process = psutil.Process(process.pid)
    samples: list[int] = []
    stop = threading.Event()
    sampler = threading.Thread(target=sample_memory, args=(ps_process, samples, stop))
    sampler.start()
    stdout, stderr = process.communicate()
    stop.set()
    sampler.join()
    process_seconds = time.perf_counter() - started
    return {
        "returncode": process.returncode,
        "stdout": stdout,
        "stderr": stderr,
        "process_seconds": process_seconds,
        "peak_rss_bytes": max(samples) if samples else None,
    }


def ensure_fixture(rows: int) -> Path:
    fixture_dir = WORK / f"input-{rows}"
    fixture_dir.mkdir(parents=True, exist_ok=True)
    fixture = fixture_dir / "bench-input.xlsx"
    if not fixture.exists():
        completed = subprocess.run(
            [sys.executable, str(SCRIPTS / "make_fixture.py"), "--bench-rows", str(rows)],
            cwd=fixture_dir,
            text=True,
            capture_output=True,
            check=False,
        )
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr)
    return fixture


def summarize(runs: list[dict]) -> list[dict]:
    groups: dict[tuple[str, int], list[dict]] = {}
    for run in runs:
        if run["returncode"] == 0:
            groups.setdefault((run["operation"], run["rows"]), []).append(run)

    summary = []
    for (operation, rows), group in sorted(groups.items()):
        summary.append(
            {
                "operation": operation,
                "rows": rows,
                "repetitions": len(group),
                "median_seconds": round(statistics.median(run["wall_seconds"] for run in group), 4),
                "median_peak_rss_bytes": round(statistics.median(run["peak_rss_bytes"] for run in group)),
                "output_bytes": group[-1]["output_bytes"],
            }
        )
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sizes", default="10000,100000")
    parser.add_argument("--repeat", type=int, default=3)
    args = parser.parse_args()
    sizes = [int(value) for value in args.sizes.split(",")]

    WORK.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    fixtures = {rows: ensure_fixture(rows) for rows in sizes}

    runs = []
    for rows in sizes:
        for operation in OPERATIONS:
            for repetition in range(1, args.repeat + 1):
                cwd = WORK / f"run-{rows}-{operation}-{repetition}"
                cwd.mkdir(parents=True, exist_ok=True)
                completed = run_timed(
                    [
                        sys.executable,
                        str(SCRIPTS / "benchmark_one.py"),
                        operation,
                        str(rows),
                        str(fixtures[rows]),
                    ],
                    cwd,
                )
                record = {
                    "operation": operation,
                    "rows": rows,
                    "repetition": repetition,
                    "returncode": completed["returncode"],
                    "process_seconds": round(completed["process_seconds"], 4),
                    "peak_rss_bytes": completed["peak_rss_bytes"],
                    "stderr": completed["stderr"].strip(),
                }
                if completed["returncode"] == 0:
                    payload = json.loads(completed["stdout"])
                    record.update(payload)
                    record["wall_seconds"] = round(payload["operation_wall_seconds_inside"], 4)
                runs.append(record)
                state = "ok" if completed["returncode"] == 0 else "failed"
                print(f"{operation} {rows} rep{repetition}: {state}")

    data = {
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "methodology": {
            "description": "Each operation ran in a fresh Python subprocess. Peak RSS was sampled externally every 5 ms; operation seconds exclude interpreter startup and imports.",
            "sizes": sizes,
            "repetitions_per_operation": args.repeat,
        },
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "cpu_count": psutil.cpu_count(logical=True),
            "memory_bytes": psutil.virtual_memory().total,
            "pandas": package_version("pandas"),
            "openpyxl": package_version("openpyxl"),
            "xlsxwriter": package_version("xlsxwriter"),
            "python-calamine": package_version("python-calamine"),
        },
        "runs": runs,
        "summary": summarize(runs),
    }
    output = RESULTS / "benchmark-results.json"
    output.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"wrote {output}")


if __name__ == "__main__":
    main()
