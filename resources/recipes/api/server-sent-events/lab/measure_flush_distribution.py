#!/usr/bin/env python3
"""Measure repeated flush timing for the canonical SSE stream."""

import argparse
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from run_conformance import CANONICAL, collect


def measure_backend(base, repeats):
    with urllib.request.urlopen(base + "/healthz", timeout=3) as response:
        health = json.loads(response.read().decode())

    runs = []
    for index in range(1, repeats + 1):
        status, headers, body, chunks, eof = collect(base + "/canonical")
        times = [chunk["at_ms"] for chunk in chunks]
        runs.append(
            {
                "run": index,
                "status": status,
                "exact_bytes": body == CANONICAL,
                "eof": eof,
                "observed_bytes": len(body),
                "chunks": chunks,
                "frame_times_ms": times,
            }
        )
        time.sleep(0.05)

    def check_run(run):
        times = run["frame_times_ms"]
        return (
            run["status"] == 200
            and run["exact_bytes"]
            and run["eof"]
            and len(times) == 3
            and times[0] < times[1] < times[2]
            and times[2] - times[0] > 300
        )

    return {
        "runtime": health.get("runtime"),
        "framework": health.get("framework"),
        "runs": runs,
        "checks": {
            "all_exact_bytes": all(run["exact_bytes"] for run in runs),
            "all_three_flush_chunks": all(len(run["frame_times_ms"]) == 3 for run in runs),
            "all_incremental_and_delayed": all(check_run(run) for run in runs),
        },
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--backend", action="append", required=True, help="name=http://host:port")
    parser.add_argument("--repeats", type=int, default=10)
    parser.add_argument("--out", default="results/flush-distribution.json")
    args = parser.parse_args()

    backends = {}
    for item in args.backend:
        name, base = item.split("=", 1)
        backends[name] = measure_backend(base.rstrip("/"), args.repeats)

    checks = {
        name: all(backend["checks"].values()) and len(backend["runs"]) == args.repeats
        for name, backend in backends.items()
    }
    result = {
        "label": "sse-canonical-flush-distribution",
        "measured_on": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runner": "lab/measure_flush_distribution.py",
        "repeats_per_backend": args.repeats,
        "backends": backends,
        "checks": checks,
    }

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(checks, indent=2))
    print("wrote", out)

    if not all(checks.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
