"""Benchmark orchestrator: runs every implementation as a subprocess and
measures wall time and peak RSS externally with psutil, so the methodology
is identical across Python, Node and Java.

Usage:
    python scripts/run_benchmarks.py [--rows 500000]

Writes results/benchmark-results.json. Intermediate export files go to
results/tmp/ and are deleted after their size is recorded.
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import psutil

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "export-fixture.sqlite"
TMP = ROOT / "results" / "tmp"
RESULTS = ROOT / "results" / "benchmark-results.json"
JAVA_HOME = os.environ.get("EXPORT_JAVA_HOME", "")
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"
PYTHON = str(VENV_PY if VENV_PY.exists() else Path(sys.executable))


def find_java_tool(name: str) -> str:
    if JAVA_HOME:
        candidate = Path(JAVA_HOME) / "bin" / f"{name}.exe"
        if candidate.exists():
            return str(candidate)
    found = shutil.which(name)
    if found:
        return found
    for base in [Path("C:/Program Files/JetBrains")]:
        for jbr in sorted(base.glob("*/jbr/bin")):
            candidate = jbr / f"{name}.exe"
            if candidate.exists():
                return str(candidate)
    raise RuntimeError(f"{name} not found; set EXPORT_JAVA_HOME")


def sample_peak_rss(proc: psutil.Process, stop: threading.Event, out: dict) -> None:
    peak = 0
    while not stop.is_set():
        try:
            rss = proc.memory_info().rss
            for child in proc.children(recursive=True):
                try:
                    rss += child.memory_info().rss
                except psutil.Error:
                    pass
            peak = max(peak, rss)
        except psutil.Error:
            break
        stop.wait(0.015)
    out["peak_rss"] = peak


def run_one(label: str, cmd: list[str], rows: int, out_file: Path) -> dict:
    if out_file.exists():
        out_file.unlink()
    start = time.perf_counter()
    proc = subprocess.Popen(
        cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        cwd=ROOT, text=True,
    )
    stop = threading.Event()
    sample: dict = {}
    ps_proc = psutil.Process(proc.pid)
    thread = threading.Thread(target=sample_peak_rss, args=(ps_proc, stop, sample), daemon=True)
    thread.start()
    stdout, stderr = proc.communicate()
    stop.set()
    thread.join(timeout=2)
    wall = time.perf_counter() - start
    record = {
        "label": label,
        "rows": rows,
        "wall_seconds": round(wall, 3),
        "peak_rss_bytes": sample.get("peak_rss", 0),
        "returncode": proc.returncode,
    }
    if proc.returncode == 0 and out_file.exists():
        record["output_bytes"] = out_file.stat().st_size
        record["rows_per_second"] = round(rows / wall) if wall else None
    else:
        record["error"] = (stderr or "")[-800:]
    return record


def compile_java() -> None:
    javac = find_java_tool("javac")
    lib_dir = ROOT / "java" / "lib"
    classpath = ";".join(str(p) for p in sorted(lib_dir.glob("*.jar")))
    cmd = [javac, "-cp", classpath, "-d", str(ROOT / "java" / "classes"),
           str(ROOT / "java" / "ExportBench.java")]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"javac failed:\n{proc.stderr[-1500:]}")
    print("java compiled ok")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--rows", type=int, default=500_000)
    parser.add_argument("--only", default="")
    args = parser.parse_args()
    TMP.mkdir(parents=True, exist_ok=True)

    if not FIXTURE.exists():
        subprocess.run([PYTHON, str(ROOT / "scripts" / "make_fixture.py"),
                        "--rows", str(max(args.rows, 500_000))], check=True)

    compile_java()
    java = find_java_tool("java")
    java_cp = f"{ROOT / 'java' / 'classes'};" + ";".join(
        str(p) for p in sorted((ROOT / "java" / "lib").glob("*.jar")))

    def py(mode):
        return [PYTHON, str(ROOT / "python" / "bench_export.py"), mode]

    def node(mode):
        return ["node", str(ROOT / "node" / "bench_export.cjs"), mode]

    def jvm(mode):
        return [java, "-Xmx6g", "-cp", java_cp, "ExportBench", mode]

    matrix = []
    for mode in ["csv-stream", "csv-buffered", "pandas-memory", "openpyxl-memory", "openpyxl-writeonly"]:
        matrix.append((f"python/{mode}", py(mode), "csv" if "csv" in mode or "pandas" in mode else "xlsx"))
    for mode in ["fastcsv-stream", "xlsx-memory"]:
        matrix.append((f"node/{mode}", node(mode), "csv" if "csv" in mode else "xlsx"))
    for mode in ["csv-stream", "xssf-memory", "sxssf-stream"]:
        matrix.append((f"java/{mode}", jvm(mode), "csv" if mode == "csv-stream" else "xlsx"))

    runs = []
    for label, cmd, fmt in matrix:
        runs.append((label, cmd, args.rows, fmt))
    # scaling series: python implementations at smaller sizes, to show
    # the shape of the curve rather than a single point
    for rows in [50_000, 100_000, 250_000]:
        for mode in ["csv-stream", "pandas-memory", "openpyxl-memory", "openpyxl-writeonly"]:
            fmt = "csv" if "csv" in mode or "pandas" in mode else "xlsx"
            runs.append((f"python/{mode}", py(mode), rows, fmt))

    if args.only:
        runs = [r for r in runs if args.only in r[0]]

    results = []
    for label, cmd, rows, fmt in runs:
        ext = "csv" if fmt == "csv" else "xlsx"
        out_file = TMP / f"{label.replace('/', '_')}-{rows}.{ext}"
        full_cmd = cmd + ["--db", str(FIXTURE)] if "python" in label else cmd
        if "python" in label:
            full_cmd = cmd + ["--db", str(FIXTURE), "--rows", str(rows), "--out", str(out_file)]
        elif "node" in label:
            full_cmd = cmd + [str(FIXTURE), str(rows), str(out_file)]
        else:
            full_cmd = cmd + [str(FIXTURE), str(rows), str(out_file)]
        print(f"running {label} rows={rows} ...", flush=True)
        record = run_one(label, full_cmd, rows, out_file)
        record["format"] = fmt
        print(f"  wall={record['wall_seconds']}s peak_rss={record['peak_rss_bytes']/1e6:.0f}MB "
              f"out={record.get('output_bytes', 0)/1e6:.1f}MB rc={record['returncode']}", flush=True)
        if record["returncode"] != 0:
            print(f"  ERROR: {record.get('error', '')[:300]}", flush=True)
        results.append(record)
        if out_file.exists():
            out_file.unlink()

    env = {
        "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "machine": {
            "os": f"{platform.system()} {platform.release()}",
            "cpu": platform.processor() or "unknown",
            "logical_cpus": psutil.cpu_count(),
            "ram_bytes": psutil.virtual_memory().total,
        },
        "versions": {
            "python": platform.python_version(),
            "node": subprocess.run(["node", "--version"], capture_output=True, text=True).stdout.strip(),
            "java": subprocess.run([java, "-version"], capture_output=True, text=True).stderr.splitlines()[0],
            "pandas": __import__("pandas").__version__ if "pandas" in sys.modules or True else "?",
            "openpyxl": "?",
        },
        "methodology": (
            "Each implementation runs as a fresh subprocess exporting the same rows from "
            "export-fixture.sqlite. Wall time measured around the subprocess; peak RSS sampled "
            "every 15ms externally with psutil (process + children). Output file size recorded, "
            "then the file is deleted. JVM runs with -Xmx6g so heap limits do not distort the "
            "comparison; RSS includes each runtime's baseline, so compare shapes within a "
            "runtime before comparing absolutes across runtimes."
        ),
        "runs": results,
    }
    try:
        import openpyxl
        env["versions"]["openpyxl"] = openpyxl.__version__
        import pandas
        env["versions"]["pandas"] = pandas.__version__
    except ImportError:
        pass
    RESULTS.write_text(json.dumps(env, indent=2), encoding="utf-8")
    print(f"\nwrote {RESULTS}")


if __name__ == "__main__":
    main()
