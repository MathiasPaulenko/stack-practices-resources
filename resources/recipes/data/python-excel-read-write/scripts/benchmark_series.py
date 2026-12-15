"""Measure RSS over time for representative 100K-row write operations.

The benchmark matrix reports peak memory per operation, but the interesting
part of streaming writes is the shape over time: normal writers climb while
rows are appended, streaming writers plateau after imports. One measured run
per operation; the JSON keeps every sample.
"""

import json
import platform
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
WORK = ROOT / "scratch" / "series"
RESULTS = ROOT / "results"
ROWS = 100000

OPERATIONS = [
    "openpyxl-normal-write",
    "openpyxl-writeonly-write",
    "xlsxwriter-write",
    "xlsxwriter-constant-memory-write",
]

SAMPLE_INTERVAL_SECONDS = 0.005


def ensure_fixture() -> Path:
    fixture_dir = ROOT / "scratch" / "benchmark" / f"input-{ROWS}"
    fixture_dir.mkdir(parents=True, exist_ok=True)
    fixture = fixture_dir / "bench-input.xlsx"
    if not fixture.exists():
        completed = subprocess.run(
            [sys.executable, str(SCRIPTS / "make_fixture.py"), "--bench-rows", str(ROWS)],
            cwd=fixture_dir,
            text=True,
            capture_output=True,
            check=False,
        )
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr)
    return fixture


def measure_series(operation: str, fixture: Path) -> dict:
    cwd = WORK / f"run-{operation}"
    cwd.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()
    process = subprocess.Popen(
        [sys.executable, str(SCRIPTS / "benchmark_one.py"), operation, str(ROWS), str(fixture)],
        cwd=cwd,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    ps_process = psutil.Process(process.pid)
    samples: list[list[float]] = []
    stop = threading.Event()

    def sample() -> None:
        while not stop.is_set():
            try:
                total = ps_process.memory_info().rss
                for child in ps_process.children(recursive=True):
                    try:
                        total += child.memory_info().rss
                    except psutil.Error:
                        pass
                samples.append([round(time.perf_counter() - started, 4), total])
            except psutil.Error:
                pass
            stop.wait(SAMPLE_INTERVAL_SECONDS)

    sampler = threading.Thread(target=sample)
    sampler.start()
    stdout, stderr = process.communicate()
    stop.set()
    sampler.join()
    wall_seconds = time.perf_counter() - started

    if process.returncode != 0:
        raise RuntimeError(f"{operation} failed: {stderr.strip()}")

    payload = json.loads(stdout)
    return {
        "operation": operation,
        "rows": ROWS,
        "wall_seconds": round(wall_seconds, 4),
        "operation_seconds_inside": payload["operation_wall_seconds_inside"],
        "sample_interval_ms": round(SAMPLE_INTERVAL_SECONDS * 1000),
        "samples": samples,
    }


def main() -> None:
    WORK.mkdir(parents=True, exist_ok=True)
    RESULTS.mkdir(exist_ok=True)
    fixture = ensure_fixture()

    series = []
    for operation in OPERATIONS:
        result = measure_series(operation, fixture)
        peak_mb = max(sample[1] for sample in result["samples"]) / 1e6
        print(
            f"{operation}: {result['wall_seconds']:.2f}s wall, "
            f"peak {peak_mb:.0f} MB, {len(result['samples'])} samples"
        )
        series.append(result)

    data = {
        "measured_at": datetime.now(timezone.utc).isoformat(),
        "methodology": {
            "description": (
                "One measured run per operation at 100,000 rows, each in a fresh Python subprocess. "
                "RSS of the process tree was sampled externally every 5 ms from spawn to exit, so the "
                "curves include interpreter startup and imports before the write phase. Unlike the "
                "benchmark matrix these are single runs, not medians: they document shape, not rankings."
            ),
            "rows": ROWS,
        },
        "environment": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "pandas": package_version("pandas"),
            "openpyxl": package_version("openpyxl"),
            "xlsxwriter": package_version("xlsxwriter"),
        },
        "series": series,
    }
    output = RESULTS / "benchmark-series.json"
    output.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print(f"wrote {output}")


if __name__ == "__main__":
    main()
