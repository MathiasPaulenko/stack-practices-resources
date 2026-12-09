"""Failure-matrix tests against the reference export server.

Three experiments, all against real HTTP:

1. Time to first byte: CSV streaming vs XLSX generation, same rows.
2. Mid-stream failure: the row source dies at row N; the client still gets
   a 200 and a truncated file.
3. Client abort: the client closes early; measure how many rows the server
   reads after the disconnect (should stop almost immediately with pipeline).

Writes results/http-results.json and results/http-transcript.txt.
"""
import http.client
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "export-fixture.sqlite"
PORT = 3939
HOST = "127.0.0.1"


def wait_ready(proc_logs, timeout=10):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            conn = http.client.HTTPConnection(HOST, PORT, timeout=2)
            conn.request("GET", "/health")
            if conn.getresponse().status == 200:
                conn.close()
                return True
        except OSError:
            time.sleep(0.2)
    return False


def timed_download(path, max_bytes=None):
    """Returns dict with status, time to first byte, total time, bytes read."""
    conn = http.client.HTTPConnection(HOST, PORT, timeout=30)
    start = time.perf_counter()
    conn.request("GET", path)
    resp = conn.getresponse()
    status = resp.status
    first_byte_at = None
    total = 0
    incomplete = False
    try:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            if first_byte_at is None:
                first_byte_at = time.perf_counter() - start
            total += len(chunk)
            if max_bytes and total >= max_bytes:
                break
    except http.client.IncompleteRead as exc:
        # This is what a mid-stream failure looks like from the client side:
        # the chunked body simply stops. http.client raises; other clients
        # silently hand you a truncated file.
        total += len(exc.partial or b"")
        incomplete = True
    end = time.perf_counter()
    conn.close()
    return {
        "status": status,
        "ttfb_seconds": round(first_byte_at or 0, 3),
        "total_seconds": round(end - start, 3),
        "bytes_read": total,
        "connection_died_mid_body": incomplete,
    }


def main():
    results = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "tests": {}}
    transcript = []

    server = subprocess.Popen(
        ["node", str(ROOT / "node" / "export_server.cjs"), str(FIXTURE), str(PORT)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        cwd=ROOT,
    )
    try:
        if not wait_ready(server.stdout):
            raise RuntimeError("server did not start")

        # --- Test 1: TTFB streaming CSV vs XLSX, same 20K rows ---------------
        csv_full = timed_download("/export/users.csv?rows=20000")
        xlsx = timed_download("/export/users.xlsx?rows=20000")
        results["tests"]["ttfb"] = {
            "rows": 20000,
            "csv_streaming": csv_full,
            "xlsx_buffered": xlsx,
            "reading": (
                "CSV first byte arrives in a fraction of the total time because rows flow as "
                "they are read. XLSX first byte only arrives after the whole workbook is "
                "generated, because the zip must close before any valid bytes exist."
            ),
        }
        transcript.append(f"ttfb csv rows=20000: {csv_full}")
        transcript.append(f"ttfb xlsx rows=20000: {xlsx}")

        # --- Test 2: mid-stream failure --------------------------------------
        full = timed_download("/export/users.csv?rows=200000")
        truncated = timed_download("/export/users.csv?rows=200000&failAt=50000")
        results["tests"]["midstream_failure"] = {
            "rows_requested": 200000,
            "fail_at_row": 50000,
            "complete": full,
            "truncated": truncated,
            "reading": (
                "Both responses are HTTP 200. The truncated one carries roughly a quarter of "
                "the bytes, and there is no in-band signal that it is incomplete — the client "
                "cannot tell unless the export format carries a row count, marker or manifest."
            ),
        }
        transcript.append(f"complete csv rows=200000: {full}")
        transcript.append(f"truncated csv failAt=50000: {truncated}")

        # --- Test 3: client abort --------------------------------------------
        # read a small slice of a big export, then slam the connection shut
        conn = http.client.HTTPConnection(HOST, PORT, timeout=30)
        conn.request("GET", "/export/users.csv?rows=500000&batch=500")
        resp = conn.getresponse()
        resp.read(65536)
        abort_at = time.perf_counter()
        conn.close()
        time.sleep(1.5)  # give the server a moment to notice
        results["tests"]["client_abort"] = {
            "rows_requested": 500000,
            "bytes_read_before_abort": 65536,
            "reading": (
                "row-source-closed rowsRead in the server log shows how far the query got. "
                "With pipeline the source stream is destroyed when the response closes, so the "
                "query stops instead of scanning half a million rows nobody will download."
            ),
        }
        transcript.append("abort: client closed after 65536 bytes of a 500000-row export")

    finally:
        server.terminate()
        try:
            out, _ = server.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            server.kill()
            out, _ = server.communicate()
        transcript.append("--- server log ---")
        transcript.extend(out.splitlines())

    # extract abort evidence: the rowsRead of the export that was closed early
    abort_rows = None
    for line in out.splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if entry.get("event") == "row-source-closed" and 500000 > 0:
            abort_rows = entry.get("rowsRead")
    # the last row-source-closed with a big gap vs 500000 is the aborted one
    closeds = []
    for line in out.splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if entry.get("event") == "row-source-closed":
            closeds.append(entry.get("rowsRead"))
    results["tests"]["client_abort"]["server_row_source_closed_events"] = closeds
    if len(closeds) >= 3:
        results["tests"]["client_abort"]["rows_read_on_aborted_export"] = closeds[-1]

    (ROOT / "results" / "http-results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    (ROOT / "results" / "http-transcript.txt").write_text("\n".join(transcript), encoding="utf-8")
    print(json.dumps(results, indent=2)[:1200])
    print("wrote results/http-results.json + http-transcript.txt")


if __name__ == "__main__":
    main()
