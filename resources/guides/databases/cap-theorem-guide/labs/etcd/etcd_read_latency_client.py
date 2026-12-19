#!/usr/bin/env python3
"""Measure paired etcd read requests from inside the lab Docker network."""

from __future__ import annotations

import argparse
import base64
import http.client
import json
import sys
import time
from datetime import datetime, timezone

MODES = ("linearizable", "serializable")


def measure_read(conn: http.client.HTTPConnection, payload: str, expected_value: str, target: str, role: str, mode: str, iteration: int, order: str) -> dict[str, object]:
    started_at = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    started = time.perf_counter_ns()
    conn.request("POST", "/v3/kv/range", body=payload, headers={"Content-Type": "application/json"})
    response = conn.getresponse()
    body = response.read()
    elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000

    if response.status != 200:
        raise RuntimeError(f"{target} returned HTTP {response.status}: {body[:300]!r}")

    decoded = json.loads(body)
    kvs = decoded.get("kvs", [])
    value = ""
    if kvs:
        value = base64.b64decode(kvs[0].get("value", "")).decode("utf-8")
    revision = int(decoded.get("header", {}).get("revision", 0))

    return {
        "measured_at": started_at,
        "target_member": target,
        "target_role": role,
        "mode": mode,
        "iteration": iteration,
        "order": order,
        "latency_ms": round(elapsed_ms, 4),
        "http_status": response.status,
        "revision": revision,
        "value_matches": value == expected_value,
    }


def probe_target(target: str, role: str, key: str, expected_value: str, samples: int, warmup: int) -> list[dict[str, object]]:
    key64 = base64.b64encode(key.encode("utf-8")).decode("ascii")
    payloads = {
        "linearizable": json.dumps({"key": key64, "serializable": False}, separators=(",", ":")),
        "serializable": json.dumps({"key": key64, "serializable": True}, separators=(",", ":")),
    }
    conn = http.client.HTTPConnection(target, 2379, timeout=5)

    try:
        for index in range(warmup):
            modes = MODES if index % 2 == 0 else tuple(reversed(MODES))
            for mode in modes:
                measure_read(conn, payloads[mode], expected_value, target, role, mode, -1, "warmup")

        rows: list[dict[str, object]] = []
        for iteration in range(samples):
            modes = MODES if iteration % 2 == 0 else tuple(reversed(MODES))
            order = f"{modes[0]}-first"
            for mode in modes:
                rows.append(measure_read(conn, payloads[mode], expected_value, target, role, mode, iteration, order))
        return rows
    finally:
        conn.close()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--targets", required=True, help="Comma-separated member names, for example cap-etcd1,cap-etcd2,cap-etcd3")
    parser.add_argument("--leader", required=True, help="Member name that was leader when the probe started")
    parser.add_argument("--key", default="cap-lab/latency-key")
    parser.add_argument("--expected-value", default="probe-value")
    parser.add_argument("--samples", type=int, default=500, help="Measured samples per mode and member")
    parser.add_argument("--warmup", type=int, default=30, help="Warmup pairs per member")
    args = parser.parse_args()

    rows: list[dict[str, object]] = []
    for target in [item.strip() for item in args.targets.split(",") if item.strip()]:
        role = "leader" if target == args.leader else "follower"
        rows.extend(probe_target(target, role, args.key, args.expected_value, args.samples, args.warmup))

    json.dump(rows, sys.stdout, separators=(",", ":"))
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
