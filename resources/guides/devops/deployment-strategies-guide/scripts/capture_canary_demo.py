#!/usr/bin/env python3
"""Print compact live evidence for a real canary measurement run."""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONTEXT = "kind-deployment-strategies-lab"
NAMESPACE = "lab-canary"
OUTPUT = ROOT / "results" / "vhs-canary-demo"


def kubectl_json(*args):
    result = subprocess.run(
        ["kubectl", "--context", CONTEXT, *args, "-o", "json"],
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    if result.returncode != 0:
        return {}
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError:
        return {}


def rollout_snapshot():
    rollout = kubectl_json("-n", NAMESPACE, "get", "rollout", "demo-canary")
    status = rollout.get("status", {})
    analyses = kubectl_json("-n", NAMESPACE, "get", "analysisrun")
    analysis_items = analyses.get("items", [])
    analysis_phase = "-"
    if analysis_items:
        newest = max(
            analysis_items,
            key=lambda item: item.get("metadata", {}).get("creationTimestamp", ""),
        )
        analysis_phase = newest.get("status", {}).get("phase", "-")
    return {
        "phase": status.get("phase", "-"),
        "abort": status.get("abort", False),
        "ready": status.get("readyReplicas", 0),
        "step": status.get("currentStepIndex", 0),
        "analysis": analysis_phase,
    }


def traffic_counts():
    result = subprocess.run(
        ["kubectl", "--context", CONTEXT, "-n", NAMESPACE, "logs", "pod/loadgen"],
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    v2 = 0
    errors = 0
    if result.returncode == 0:
        for line in result.stdout.splitlines():
            parts = line.split(",")
            if len(parts) >= 3 and parts[2] == "v2":
                v2 += 1
                try:
                    errors += int(parts[1]) >= 500
                except ValueError:
                    pass
    return v2, errors


def print_status(process=None, timeout=100):
    started = time.monotonic()
    last_payload = ""
    last_tick = -10.0
    last_snap = {}
    abort_seen_at = None
    while time.monotonic() - started < timeout:
        snap = rollout_snapshot()
        if snap["phase"] != "-":
            last_snap = snap
        if snap["abort"] and abort_seen_at is None:
            abort_seen_at = time.monotonic()
        elapsed = time.monotonic() - started
        v2_requests, v2_errors = traffic_counts()
        payload = (
            f"rollout={snap['phase']:<11} analysis={snap['analysis']:<10} "
            f"abort={str(snap['abort']).lower()} ready={snap['ready']}/4 "
            f"v2req={v2_requests} v2err={v2_errors}"
        )
        if payload != last_payload or elapsed - last_tick >= 2:
            print(f"[{elapsed:04.1f}s] {payload}", flush=True)
            last_payload = payload
            last_tick = elapsed
        if process is not None and process.poll() is not None:
            break
        if process is None and abort_seen_at is not None and time.monotonic() - abort_seen_at >= 4:
            break
        time.sleep(0.5)
    if process is not None:
        return process.wait()
    return 0, last_snap


def run_capture():
    command = [
        sys.executable,
        str(ROOT / "scripts" / "run_experiment.py"),
        "--runs",
        "1",
        "--arms",
        "canary",
        "--skip-setup",
        "--output",
        str(OUTPUT),
    ]
    print("running one real canary arm in kind; traffic is generated inside the cluster", flush=True)
    process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    rc = print_status(process)
    if rc != 0:
        raise SystemExit(rc)
    print("raw request log: results/raw/vhs-canary-demo-canary-run-1.log", flush=True)


def observe_capture(run_index):
    print(
        f"observing measurement run {run_index}; the experiment runner owns the release and traffic",
        flush=True,
    )
    rc, snap = print_status(process=None)
    print(
        f"final: rollout={snap.get('phase', '-')} analysis={snap.get('analysis', '-')} "
        f"abort={str(snap.get('abort', False)).lower()} ready={snap.get('ready', 0)}/4",
        flush=True,
    )
    print(
        "raw request log: "
        f"results/raw/deployment-strategies-measurements-canary-run-{run_index}.log",
        flush=True,
    )
    if rc != 0:
        raise SystemExit(rc)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--observe-existing", action="store_true")
    parser.add_argument("--run-index", type=int, default=1)
    args = parser.parse_args()
    if args.observe_existing:
        observe_capture(args.run_index)
    else:
        run_capture()


if __name__ == "__main__":
    main()
