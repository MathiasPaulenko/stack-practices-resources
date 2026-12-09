"""Measures time-to-first-byte scaling: same endpoints, growing row counts.

The single-size TTFB test shows the zip-close effect once; this run shows the
shape — CSV streaming first byte stays flat as rows grow, XLSX first byte
grows with generation time because nothing valid exists before the zip closes.

Each size is measured REPS times per format; the JSON records every repetition
plus the median. Published figures are medians of 3 runs — single runs are too
noisy to support trend claims (a one-run version of this dataset inverted the
100K/200K ordering).
Writes results/ttfb-scaling.json.
"""

import http.client
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST, PORT = "127.0.0.1", 3943
SIZES = [5_000, 20_000, 50_000, 100_000, 200_000]
REPS = 3


def wait_ready(proc):
    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            conn = http.client.HTTPConnection(HOST, PORT, timeout=2)
            conn.request("GET", "/health")
            if conn.getresponse().status == 200:
                return True
        except OSError:
            time.sleep(0.2)
    raise RuntimeError("server did not become ready")


def timed(path):
    conn = http.client.HTTPConnection(HOST, PORT, timeout=60)
    start = time.perf_counter()
    conn.request("GET", path)
    resp = conn.getresponse()
    first = resp.read(1)
    ttfb = time.perf_counter() - start
    total_bytes = len(first)
    while True:
        chunk = resp.read(65536)
        if not chunk:
            break
        total_bytes += len(chunk)
    total = time.perf_counter() - start
    conn.close()
    return {"status": resp.status, "ttfb_seconds": round(ttfb, 4),
            "total_seconds": round(total, 4), "bytes_read": total_bytes}


def measure(rows):
    csv_reps, xlsx_reps = [], []
    for _ in range(REPS):
        csv_reps.append(timed(f"/export/users.csv?rows={rows}"))
    for _ in range(REPS):
        xlsx_reps.append(timed(f"/export/users.xlsx?rows={rows}"))

    def med(reps, key):
        return round(statistics.median(r[key] for r in reps), 4)

    return {
        "rows": rows,
        "reps": REPS,
        "csv_streaming": {"median_ttfb_seconds": med(csv_reps, "ttfb_seconds"),
                          "median_total_seconds": med(csv_reps, "total_seconds"),
                          "repetitions": csv_reps},
        "xlsx_buffered": {"median_ttfb_seconds": med(xlsx_reps, "ttfb_seconds"),
                          "median_total_seconds": med(xlsx_reps, "total_seconds"),
                          "repetitions": xlsx_reps},
    }


def main():
    log_file = open(ROOT / "results" / "tmp" / "ttfb-scaling-server.log", "w", encoding="utf-8")
    proc = subprocess.Popen(
        ["node", str(ROOT / "node" / "export_server.cjs"), str(ROOT / "export-fixture.sqlite"), str(PORT)],
        stdout=log_file, stderr=subprocess.STDOUT, text=True)
    try:
        wait_ready(proc)
        out = {"measured_at": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
               "methodology": "TTFB scaling on the lab reference endpoints: CSV streaming vs buffered "
                              "SheetJS XLSX, same machine. Published figures are medians of 3 repetitions "
                              "per size and format; every repetition is recorded in this file.",
               "runs": []}
        for rows in SIZES:
            r = measure(rows)
            out["runs"].append(r)
            print(f"rows={rows} csv ttfb med={r['csv_streaming']['median_ttfb_seconds']}s "
                  f"xlsx ttfb med={r['xlsx_buffered']['median_ttfb_seconds']}s", flush=True)
        dest = ROOT / "results" / "ttfb-scaling.json"
        dest.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print(f"wrote {dest}")
    finally:
        proc.kill()


if __name__ == "__main__":
    sys.exit(main())
