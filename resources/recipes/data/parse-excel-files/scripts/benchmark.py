"""Benchmark harness: spawn each extraction op as a subprocess, poll peak RSS
with psutil, measure wall time. Writes results/benchmark-results.json.

Methodology notes:
- one process per measurement, so peak RSS is per-operation and comparable
  across languages
- the poller samples every 5 ms; short-lived peaks between samples can be
  missed, which is why the numbers are a lower bound — still consistent
  across ops because all are sampled the same way
- checksums must agree across engines for the comparison to mean anything;
  sheetjs-csv converts to text first, so its checksum is character volume and
  is not comparable — it exists to measure cost, not correctness
"""

import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import psutil

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RESULTS = ROOT / "results"

sys.path.insert(0, str(HERE))
import javaenv  # noqa: E402


def java_ops():
    if not javaenv.java_ready():
        return {}
    return {
        "poi-full": javaenv.java_cmd("BenchPoi", "poi-full"),
        "poi-sax": javaenv.java_cmd("BenchPoi", "poi-sax"),
    }


OP = {
    "openpyxl-normal": [sys.executable, str(HERE / "bench_op.py"), "openpyxl-normal"],
    "openpyxl-readonly": [sys.executable, str(HERE / "bench_op.py"), "openpyxl-readonly"],
    "pandas-openpyxl": [sys.executable, str(HERE / "bench_op.py"), "pandas-openpyxl"],
    "pandas-calamine": [sys.executable, str(HERE / "bench_op.py"), "pandas-calamine"],
    "sheetjs-full": ["node", str(HERE / "bench.mjs"), "sheetjs-full"],
    "sheetjs-csv": ["node", str(HERE / "bench.mjs"), "sheetjs-csv"],
    "exceljs-stream": ["node", str(HERE / "bench.mjs"), "exceljs-stream"],
}


def measure(argv, reps=3):
    samples = []
    for _ in range(reps):
        peak = {"rss": 0}
        proc = subprocess.Popen(
            argv, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True
        )

        def poll():
            try:
                p = psutil.Process(proc.pid)
                while proc.poll() is None:
                    try:
                        rss = p.memory_info().rss
                        # include child processes (maven forks a JVM)
                        for child in p.children(recursive=True):
                            try:
                                rss += child.memory_info().rss
                            except psutil.Error:
                                pass
                        peak["rss"] = max(peak["rss"], rss)
                    except psutil.Error:
                        pass
                    time.sleep(0.005)
            except psutil.Error:
                pass

        start = time.perf_counter()
        t = threading.Thread(target=poll, daemon=True)
        t.start()
        out, err = proc.communicate()
        wall = time.perf_counter() - start
        t.join(timeout=1)
        checksum = None
        rows = None
        for token in out.split():
            if token.startswith("rows="):
                rows = int(token.split("=")[1])
            if token.startswith("checksum="):
                checksum = float(token.split("=")[1])
        if rows is None or checksum is None or proc.returncode != 0:
            raise SystemExit(
                f"op produced no valid output (rc={proc.returncode}): {' '.join(argv)}\n"
                f"stdout: {out[-400:]}\nstderr: {err[-400:]}"
            )
        samples.append({
            "wallSeconds": round(wall, 2),
            "peakRssMB": round(peak["rss"] / 1e6, 1),
            "rows": rows,
            "checksum": checksum,
            "exitCode": proc.returncode,
        })
    best = min(samples, key=lambda s: s["wallSeconds"])
    return {
        "runs": samples,
        "wallSecondsMedian": round(sorted(s["wallSeconds"] for s in samples)[len(samples) // 2], 2),
        "peakRssMBMax": max(s["peakRssMB"] for s in samples),
        "rows": best["rows"],
        "checksum": best["checksum"],
    }


def main():
    reps = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    ops = {**OP, **java_ops()}
    only = sys.argv[2] if len(sys.argv) > 2 else None
    results = {}
    out_path = RESULTS / "benchmark-results.json"

    def write_partial():
        partial = {"methodology": {"note": "partial run in progress"}, "results": results}
        out_path.write_text(json.dumps(partial, indent=2) + chr(10), encoding="utf-8")

    for name, argv in ops.items():
        if only and name != only:
            continue
        print(f"--- {name} ({reps} reps)", flush=True)
        results[name] = measure(argv, reps)
        write_partial()
        print(f"    wall median {results[name]['wallSecondsMedian']}s, peak RSS max {results[name]['peakRssMBMax']}MB", flush=True)

    output = {
        "methodology": {
            "note": "one subprocess per op; RSS polled every 5ms including child processes; median wall of N reps; numbers are machine-dependent and reproducible with this harness, not absolute truths",
            "file": "big.xlsx (100000 data rows x 8 cols, generated by make_fixture.py)",
            "repetitions": reps,
            "measuredAt": None,  # stamped once below if absent
            "environment": None,
        },
        "results": results,
    }
    if out_path.exists():
        prior = json.loads(out_path.read_text(encoding="utf-8"))
        output["methodology"]["measuredAt"] = prior.get("methodology", {}).get("measuredAt")
        output["methodology"]["environment"] = prior.get("methodology", {}).get("environment")
    if not output["methodology"]["measuredAt"]:
        import datetime
        import platform
        output["methodology"]["measuredAt"] = datetime.date.today().isoformat()
        output["methodology"]["environment"] = f"{platform.system()} {platform.release()}, python {platform.python_version()}, node {subprocess.run(['node', '--version'], capture_output=True, text=True).stdout.strip()}, openjdk 21"
    out_path.write_text(json.dumps(output, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"written {out_path}")


if __name__ == "__main__":
    main()
