#!/usr/bin/env python3
"""Run the etcd read-latency probe and write CSV/JSON evidence artifacts."""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

ETCD_DIR = Path(__file__).resolve().parent
ROOT = ETCD_DIR.parents[1]
RESULTS = ROOT / "results"
CLIENT_IMAGE = "python:3.12-slim"
ETCD_IMAGE = "gcr.io/etcd-development/etcd:v3.5.16"
TARGETS = ["cap-etcd1", "cap-etcd2", "cap-etcd3"]
KEY = "cap-lab/latency-key"
VALUE = "probe-value"
FIELDNAMES = [
    "measured_at",
    "target_member",
    "target_role",
    "mode",
    "iteration",
    "order",
    "latency_ms",
    "http_status",
    "revision",
    "value_matches",
]


def run_command(command: list[str], timeout: int = 60) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)


def compose(*args: str, timeout: int = 60) -> subprocess.CompletedProcess[str]:
    return run_command(["docker", "compose", "-f", str(ETCD_DIR / "docker-compose.yml"), *args], timeout=timeout)


def wait_for_cluster() -> None:
    for _ in range(45):
        result = run_command(["docker", "exec", "cap-etcd1", "etcdctl", "endpoint", "health", "--cluster"], timeout=10)
        if result.returncode == 0 and result.stdout.count("is healthy") == 3:
            return
        time.sleep(1)
    raise RuntimeError("etcd cluster did not become healthy")


def endpoint_status() -> tuple[str, dict[str, str]]:
    result = run_command(["docker", "exec", "cap-etcd1", "etcdctl", "endpoint", "status", "--cluster", "-w", "json"], timeout=10)
    if result.returncode != 0:
        raise RuntimeError(f"endpoint status failed: {result.stderr.strip()}")
    entries = json.loads(result.stdout)
    leader_id = None
    roles: dict[str, str] = {}
    for entry in entries:
        status = entry["Status"]
        leader_id = status["leader"]
        break
    leader_name = ""
    for entry in entries:
        endpoint = entry["Endpoint"]
        host = endpoint.removeprefix("http://").split(":", 1)[0]
        member = f"cap-{host}" if not host.startswith("cap-") else host
        status = entry["Status"]
        role = "leader" if status["header"]["member_id"] == leader_id else "follower"
        roles[member] = role
        if role == "leader":
            leader_name = member
    if not leader_name:
        raise RuntimeError("could not identify etcd leader")
    return leader_name, roles


def percentile(values: list[float], percent: float) -> float:
    if not values:
        raise ValueError("percentile() requires at least one value")
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * percent / 100
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    return ordered[lower] + (ordered[upper] - ordered[lower]) * fraction


def summarize(rows: list[dict[str, object]]) -> list[dict[str, object]]:
    stats: list[dict[str, object]] = []
    groups: dict[tuple[str, str, str], list[float]] = {}
    counts: dict[tuple[str, str, str], int] = {}
    mismatches: dict[tuple[str, str, str], int] = {}
    for row in rows:
        key = (str(row["target_member"]), str(row["target_role"]), str(row["mode"]))
        groups.setdefault(key, []).append(float(row["latency_ms"]))
        counts[key] = counts.get(key, 0) + 1
        if not row["value_matches"]:
            mismatches[key] = mismatches.get(key, 0) + 1

    for (member, role, mode), values in sorted(groups.items()):
        stats.append(
            {
                "member": member,
                "role": role,
                "mode": mode,
                "count": counts[(member, role, mode)],
                "mean_ms": round(statistics.mean(values), 4),
                "min_ms": round(min(values), 4),
                "p05_ms": round(percentile(values, 5), 4),
                "p25_ms": round(percentile(values, 25), 4),
                "p50_ms": round(percentile(values, 50), 4),
                "p75_ms": round(percentile(values, 75), 4),
                "p90_ms": round(percentile(values, 90), 4),
                "p95_ms": round(percentile(values, 95), 4),
                "p99_ms": round(percentile(values, 99), 4),
                "max_ms": round(max(values), 4),
                "value_mismatches": mismatches.get((member, role, mode), 0),
            }
        )
    return stats


def latency_insights(stats: list[dict[str, object]]) -> dict[str, object]:
    lookup = {(row["member"], row["mode"]): row for row in stats}
    deltas: list[dict[str, object]] = []
    for member in sorted({str(row["member"]) for row in stats}):
        linear = lookup.get((member, "linearizable"))
        serial = lookup.get((member, "serializable"))
        if not linear or not serial:
            continue
        linear_p50 = float(linear["p50_ms"])
        serial_p50 = float(serial["p50_ms"])
        deltas.append(
            {
                "member": member,
                "role": linear["role"],
                "median_delta_ms": round(linear_p50 - serial_p50, 4),
                "median_ratio": round(linear_p50 / serial_p50, 3) if serial_p50 else None,
            }
        )
    follower_deltas = [float(row["median_delta_ms"]) for row in deltas if row["role"] == "follower"]
    follower_ratios = [float(row["median_ratio"]) for row in deltas if row["role"] == "follower" and row["median_ratio"]]
    return {
        "by_member": deltas,
        "follower_median_delta_ms": round(statistics.median(follower_deltas), 4) if follower_deltas else None,
        "follower_median_ratio": round(statistics.median(follower_ratios), 3) if follower_ratios else None,
    }


def write_outputs(rows: list[dict[str, object]], stats: list[dict[str, object]], metadata: dict[str, object], datestamp: str) -> tuple[Path, Path]:
    RESULTS.mkdir(exist_ok=True)
    csv_path = RESULTS / f"etcd-read-latency-{datestamp}.csv"
    json_path = RESULTS / f"etcd-read-latency-{datestamp}.json"

    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    payload = {
        "metadata": metadata,
        "stats": stats,
        "insights": latency_insights(stats),
    }
    json_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return csv_path, json_path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=500, help="Measured samples per mode and member")
    parser.add_argument("--warmup", type=int, default=30, help="Warmup pairs per member")
    parser.add_argument("--keep-running", action="store_true", help="Leave the etcd Compose project running")
    args = parser.parse_args()

    started_wall = datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    datestamp = started_wall[:10].replace("-", "")

    compose("down", "-v", "--remove-orphans", timeout=30)
    up = compose("up", "-d", timeout=90)
    if up.returncode != 0:
        raise RuntimeError(f"docker compose up failed: {up.stderr.strip()}")

    try:
        wait_for_cluster()
        write = run_command(["docker", "exec", "cap-etcd1", "etcdctl", "put", KEY, VALUE], timeout=10)
        if write.returncode != 0 or "OK" not in write.stdout:
            raise RuntimeError(f"failed to write probe key: {write.stderr.strip() or write.stdout.strip()}")

        leader, roles = endpoint_status()
        command = [
            "docker",
            "run",
            "--rm",
            "--network",
            "cap_etcdnet",
            "-v",
            f"{ROOT}:/companion:ro",
            CLIENT_IMAGE,
            "python",
            "/companion/labs/etcd/etcd_read_latency_client.py",
            "--targets",
            ",".join(TARGETS),
            "--leader",
            leader,
            "--key",
            KEY,
            "--expected-value",
            VALUE,
            "--samples",
            str(args.samples),
            "--warmup",
            str(args.warmup),
        ]
        probe = run_command(command, timeout=240)
        if probe.returncode != 0:
            raise RuntimeError(f"latency client failed: {probe.stderr.strip() or probe.stdout[-1000:]}")
        rows = json.loads(probe.stdout)
        if len(rows) != len(TARGETS) * args.samples * 2:
            raise RuntimeError(f"expected {len(TARGETS) * args.samples * 2} rows, got {len(rows)}")
        if any(not row["value_matches"] for row in rows):
            raise RuntimeError("at least one read returned the wrong value")

        stats = summarize(rows)
        metadata = {
            "measured_at": started_wall,
            "datestamp": datestamp,
            "etcd_image": ETCD_IMAGE,
            "client_image": CLIENT_IMAGE,
            "key": KEY,
            "samples_per_mode_per_member": args.samples,
            "warmup_pairs_per_member": args.warmup,
            "targets": TARGETS,
            "roles": roles,
            "leader": leader,
            "method": "paired alternating linearizable/serializable reads over the etcd HTTP JSON gateway, one keep-alive connection per member, inside the cap_etcdnet Docker network",
            "scope": "local Docker Desktop evidence about coordination cost, not a production benchmark",
        }
        csv_path, json_path = write_outputs(rows, stats, metadata, datestamp)
        print(f"wrote {csv_path}")
        print(f"wrote {json_path}")
        insights = latency_insights(stats)
        print(f"follower median delta: {insights['follower_median_delta_ms']} ms; ratio: {insights['follower_median_ratio']}x")
    finally:
        if not args.keep_running:
            compose("down", "-v", "--remove-orphans", timeout=30)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
