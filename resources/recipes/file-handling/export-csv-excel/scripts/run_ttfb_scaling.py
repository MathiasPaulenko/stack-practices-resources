"""Measures time-to-first-byte scaling: same endpoints, growing row counts.

The single-size TTFB test shows the zip-close effect once; this run shows the
shape — CSV streaming first byte stays flat as rows grow, XLSX first byte
grows with generation time because nothing valid exists before the zip closes.
Writes results/ttfb-scaling.json.
"""

import http.client
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOST, PORT = "127.0.0.1", 3943
SIZES = [5_000, 20_000, 50_000, 100_000, 200_000]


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
    return {"status": resp.status, "ttfb_seconds": round(ttfb, 3),
            "total_seconds": round(total, 3), "bytes_read": total_bytes}


def main():
    proc = subprocess.Popen(["node", str(ROOT / "node" / "export_server.cjs"), str(ROOT / "export-fixture.sqlite"), str(PORT)],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        wait_ready(proc)
        out = {"measured_at": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
               "note": "TTFB scaling on the lab reference endpoints: CSV streaming vs buffered SheetJS XLSX, same machine.",
               "runs": []}
        for rows in SIZES:
            csv_r = timed(f"/export/users.csv?rows={rows}")
            xlsx_r = timed(f"/export/users.xlsx?rows={rows}")
            out["runs"].append({"rows": rows, "csv_streaming": csv_r, "xlsx_buffered": xlsx_r})
            print(f"rows={rows} csv ttfb={csv_r['ttfb_seconds']}s xlsx ttfb={xlsx_r['ttfb_seconds']}s", flush=True)
        dest = ROOT / "results" / "ttfb-scaling.json"
        dest.write_text(json.dumps(out, indent=2), encoding="utf-8")
        print(f"wrote {dest}")
    finally:
        proc.kill()


if __name__ == "__main__":
    sys.exit(main())
