#!/usr/bin/env python3
"""Run the deployment-control-loop experiment and write raw plus aggregate results."""

import argparse
import csv
import json
import math
import shutil
import statistics
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLUSTER_NAME = "deployment-strategies-lab"
NODE_IMAGE = "kindest/node:v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed"
ARGO_VERSION = "v1.10.2"
ARGO_INSTALL_URL = f"https://github.com/argoproj/argo-rollouts/releases/download/{ARGO_VERSION}/install.yaml"
APP_IMAGE = "deployment-lab-app:1.0.0"
CONTEXT = f"kind-{CLUSTER_NAME}"

ARMS = {
    "rolling": {
        "namespace": "lab-rolling",
        "manifest": "rolling.yaml",
        "service": "demo-rolling",
    },
    "bluegreen": {
        "namespace": "lab-bluegreen",
        "manifest": "bluegreen.yaml",
        "service": "demo-bluegreen",
    },
    "canary": {
        "namespace": "lab-canary",
        "manifest": "canary.yaml",
        "service": "demo-canary",
    },
}

COST_MODEL = {
    "rolling": {"peak_capacity_vs_normal": 1.25, "basis": "4 desired replicas + maxSurge 1"},
    "bluegreen": {"peak_capacity_vs_normal": 2.0, "basis": "2 blue replicas + 2 green replicas warm"},
    "canary": {"peak_capacity_vs_normal": 1.0, "basis": "basic canary without traffic routing redistributes the same 4 replicas between stable and canary"},
}

SERVING_REPLICAS = {"rolling": 4, "bluegreen": 2, "canary": 4}

rows_lock = threading.Lock()


def run_cmd(args, *, input_text=None, check=True, capture=True):
    result = subprocess.run(
        args,
        input=input_text,
        text=True,
        encoding="utf-8",
        errors="replace",
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )
    if check and result.returncode != 0:
        raise RuntimeError(
            f"command failed ({result.returncode}): {' '.join(args)}\n"
            f"stdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return result


def kubectl(*args, input_text=None, check=True):
    return run_cmd(
        ["kubectl", "--context", CONTEXT, *args],
        input_text=input_text,
        check=check,
    )


def wait_for(predicate, timeout, interval=0.25, description="condition"):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(interval)
    raise TimeoutError(f"timed out waiting for {description}")


def kind_binary(explicit=None):
    if explicit:
        return explicit
    found = shutil.which("kind")
    if found:
        return found
    raise RuntimeError("kind was not found in PATH; pass --kind-bin")


def ensure_cluster(args):
    kind = kind_binary(args.kind_bin)
    clusters = run_cmd([kind, "get", "clusters"]).stdout.splitlines()
    if CLUSTER_NAME not in clusters:
        print(f"creating kind cluster {CLUSTER_NAME}")
        run_cmd([
            kind,
            "create",
            "cluster",
            "--name",
            CLUSTER_NAME,
            "--image",
            NODE_IMAGE,
            "--wait",
            "120s",
        ], capture=False)
    if not args.skip_build:
        print("building and loading demo image")
        run_cmd(["docker", "build", "-t", APP_IMAGE, str(ROOT / "app")], capture=False)
        run_cmd([kind, "load", "docker-image", APP_IMAGE, "--name", CLUSTER_NAME], capture=False)


def ensure_platform():
    prometheus = ROOT / "manifests" / "prometheus.yaml"
    kubectl("apply", "-f", str(prometheus))
    kubectl("-n", "monitoring", "rollout", "restart", "deployment/prometheus")
    kubectl("-n", "monitoring", "rollout", "status", "deployment/prometheus", "--timeout=180s")

    crd_check = kubectl("get", "crd", "rollouts.argoproj.io", check=False)
    controller_check = kubectl("-n", "argo-rollouts", "get", "deployment", "argo-rollouts", check=False)
    if crd_check.returncode != 0 or controller_check.returncode != 0:
        print(f"installing Argo Rollouts {ARGO_VERSION}")
        kubectl("create", "namespace", "argo-rollouts", check=False)
        kubectl(
            "apply",
            "--server-side",
            "--force-conflicts",
            "-n",
            "argo-rollouts",
            "-f",
            ARGO_INSTALL_URL,
        )
    kubectl("-n", "argo-rollouts", "rollout", "status", "deployment/argo-rollouts", "--timeout=180s")


def recreate_namespace(namespace):
    existing = kubectl("get", "namespace", namespace, check=False)
    if existing.returncode == 0:
        kubectl("delete", "namespace", namespace, "--wait=true", "--timeout=90s")
    kubectl("create", "namespace", namespace)


def rollout_healthy(namespace):
    result = kubectl("-n", namespace, "get", "rollout", "demo-canary", "-o", "json", check=False)
    if result.returncode != 0:
        return False
    try:
        rollout = json.loads(result.stdout)
    except json.JSONDecodeError:
        return False
    status = rollout.get("status", {})
    return status.get("phase") == "Healthy" and status.get("readyReplicas") == 4


def apply_arm_baseline(arm):
    spec = ARMS[arm]
    namespace = spec["namespace"]
    recreate_namespace(namespace)
    kubectl("apply", "-f", str(ROOT / "manifests" / spec["manifest"]))
    if arm == "rolling":
        kubectl("-n", namespace, "rollout", "status", "deployment/demo-rolling", "--timeout=120s")
    elif arm == "bluegreen":
        kubectl("-n", namespace, "rollout", "status", "deployment/demo-blue", "--timeout=120s")
        kubectl("-n", namespace, "rollout", "status", "deployment/demo-green", "--timeout=120s")
    else:
        wait_for(lambda: rollout_healthy(namespace), 120, description="canary rollout healthy")


def loadgen_manifest(namespace, service, duration, rps):
    return f"""apiVersion: v1
kind: Pod
metadata:
  name: loadgen
  namespace: {namespace}
spec:
  restartPolicy: Never
  terminationGracePeriodSeconds: 2
  containers:
    - name: loadgen
      image: {APP_IMAGE}
      imagePullPolicy: IfNotPresent
      command: ["python", "loadgen.py"]
      env:
        - name: TARGET_URL
          value: "http://{service}.{namespace}.svc/"
        - name: DURATION_SECONDS
          value: "{duration}"
        - name: RPS
          value: "{rps}"
      resources:
        requests:
          cpu: 20m
          memory: 32Mi
        limits:
          cpu: 200m
          memory: 96Mi
"""


def parse_response_line(line):
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    parts = line.split(",")
    if len(parts) != 4:
        return None
    try:
        return {
            "t": float(parts[0]),
            "status": int(parts[1]),
            "version": parts[2],
            "latency_ms": float(parts[3]),
        }
    except ValueError:
        return None


def start_log_stream(namespace, rows, stop_event):
    process = subprocess.Popen(
        ["kubectl", "--context", CONTEXT, "-n", namespace, "logs", "-f", "pod/loadgen"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
        errors="replace",
        bufsize=1,
    )

    def reader():
        if process.stdout is None:
            return
        for line in process.stdout:
            if stop_event.is_set():
                break
            parsed = parse_response_line(line)
            if parsed:
                with rows_lock:
                    rows.append(parsed)

    thread = threading.Thread(target=reader, daemon=True)
    thread.start()
    return process, thread


def start_pod_sampler(namespace, samples, stop_event, interval=0.75):
    def poller():
        while not stop_event.is_set():
            result = kubectl("-n", namespace, "get", "pods", "-o", "json", check=False)
            if result.returncode == 0:
                try:
                    pods = json.loads(result.stdout).get("items", [])
                    total = 0
                    ready = 0
                    for pod in pods:
                        name = pod.get("metadata", {}).get("name", "")
                        if not name.startswith("demo-") or pod.get("metadata", {}).get("deletionTimestamp"):
                            continue
                        total += 1
                        conditions = pod.get("status", {}).get("conditions", [])
                        if any(condition.get("type") == "Ready" and condition.get("status") == "True" for condition in conditions):
                            ready += 1
                    samples.append({"t": time.time(), "total": total, "ready": ready})
                except json.JSONDecodeError:
                    pass
            stop_event.wait(interval)

    thread = threading.Thread(target=poller, daemon=True)
    thread.start()
    return thread


def create_loadgen(namespace, service, duration, rps):
    manifest = loadgen_manifest(namespace, service, duration, rps)
    kubectl("apply", "-f", "-", input_text=manifest)
    kubectl("-n", namespace, "wait", "--for=condition=Ready", "pod/loadgen", "--timeout=60s")


def estimate_clock_offset(namespace, probes=5):
    samples = []
    for _ in range(probes):
        before = time.time()
        result = kubectl(
            "-n",
            namespace,
            "exec",
            "pod/loadgen",
            "--",
            "python",
            "-c",
            "import time; print(f'{time.time():.6f}')",
        )
        after = time.time()
        container_time = float(result.stdout.strip())
        round_trip = after - before
        samples.append((round_trip, container_time - ((before + after) / 2)))
    samples.sort(key=lambda sample: sample[0])
    return samples[0][1]


def trigger_bad_release(arm):
    namespace = ARMS[arm]["namespace"]
    if arm == "rolling":
        kubectl(
            "-n",
            namespace,
            "set",
            "env",
            "deployment/demo-rolling",
            "APP_VERSION=v2",
            "FAIL_EVERY=3",
        )
    elif arm == "bluegreen":
        kubectl(
            "-n",
            namespace,
            "patch",
            "service",
            "demo-bluegreen",
            "--type",
            "merge",
            "-p",
            '{"spec":{"selector":{"app":"demo-green"}}}',
        )
    elif arm == "canary":
        patch = [
            {"op": "replace", "path": "/spec/template/spec/containers/0/env/0/value", "value": "v2"},
            {"op": "replace", "path": "/spec/template/spec/containers/0/env/1/value", "value": "0"},
            {"op": "replace", "path": "/spec/template/spec/containers/0/env/2/value", "value": "3"},
        ]
        kubectl(
            "-n",
            namespace,
            "patch",
            "rollout",
            "demo-canary",
            "--type",
            "json",
            "-p",
            json.dumps(patch),
        )


def rollback_manual(arm):
    namespace = ARMS[arm]["namespace"]
    if arm == "rolling":
        kubectl("-n", namespace, "rollout", "undo", "deployment/demo-rolling")
    elif arm == "bluegreen":
        kubectl(
            "-n",
            namespace,
            "patch",
            "service",
            "demo-bluegreen",
            "--type",
            "merge",
            "-p",
            '{"spec":{"selector":{"app":"demo-blue"}}}',
        )


def scripted_window_verdict(rows, now_container_time, window_seconds=5.0, threshold=0.90):
    with rows_lock:
        window_rows = [
            row
            for row in rows
            if now_container_time - window_seconds <= row["t"] <= now_container_time and row["version"] == "v2"
        ]
    if not window_rows:
        return True, 0
    successful = sum(1 for row in window_rows if 200 <= row["status"] < 500)
    return successful / len(window_rows) >= threshold, len(window_rows)


def wait_for_manual_detection(rows, offset_seconds, timeout=30, interval=2.0, failure_limit=2):
    deadline = time.monotonic() + timeout
    next_eval = time.monotonic() + interval
    consecutive_failures = 0
    while time.monotonic() < deadline:
        delay = next_eval - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        now_container = time.time() + offset_seconds
        healthy, sample_size = scripted_window_verdict(rows, now_container)
        consecutive_failures = 0 if healthy else consecutive_failures + 1
        if consecutive_failures >= failure_limit:
            return time.time()
        next_eval += interval
    raise TimeoutError("no scripted alarm threshold reached")


def parse_kubernetes_timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def wait_for_canary_abort(namespace, timeout=30):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = kubectl("-n", namespace, "get", "rollout", "demo-canary", "-o", "json", check=False)
        if result.returncode == 0:
            try:
                rollout = json.loads(result.stdout)
                status = rollout.get("status", {})
                if status.get("abort") and status.get("abortedAt"):
                    return parse_kubernetes_timestamp(status["abortedAt"])
            except (json.JSONDecodeError, ValueError):
                pass
        time.sleep(0.2)
    raise TimeoutError("Argo Rollouts did not abort the canary")


def fetch_full_logs(namespace):
    result = kubectl("-n", namespace, "logs", "pod/loadgen")
    rows = []
    comments = []
    for line in result.stdout.splitlines():
        if line.startswith("#"):
            comments.append(line)
            continue
        parsed = parse_response_line(line)
        if parsed:
            rows.append(parsed)
    return rows, comments, result.stdout


def max_v2_share(rows, trigger_time, bucket_seconds=1.0):
    buckets = {}
    for row in rows:
        if row["t"] < trigger_time:
            continue
        key = math.floor((row["t"] - trigger_time) / bucket_seconds)
        total, v2 = buckets.get(key, (0, 0))
        buckets[key] = (total + 1, v2 + (1 if row["version"] == "v2" else 0))
    shares = [v2 / total for total, v2 in buckets.values() if total >= 10]
    return max(shares, default=0.0)


def analyze_rows(rows, events, offset_seconds, arm, run_index, pod_samples=None):
    trigger = events["trigger_host"] + offset_seconds
    detection_host = events.get("detection_host")
    rollback_host = events.get("rollback_host")
    detection = detection_host + offset_seconds if detection_host else None
    rollback = rollback_host + offset_seconds if rollback_host else None

    after = [row for row in rows if row["t"] >= trigger]
    v2_rows = [row for row in after if row["version"] == "v2"]
    first_v2 = min((row["t"] for row in v2_rows), default=None)
    last_v2 = max((row["t"] for row in v2_rows), default=None)
    v2_errors = [row for row in v2_rows if row["status"] >= 500]
    first_v2_error = min((row["t"] for row in v2_errors), default=None)
    failed_after = sum(1 for row in after if row["status"] >= 500 or row["status"] == 0)
    transport_errors = sum(1 for row in after if row["status"] == 0)

    result = {
        "arm": arm,
        "run": run_index,
        "requests_total": len(rows),
        "requests_after_trigger": len(after),
        "rps_actual": len(rows) / max(1.0, rows[-1]["t"] - rows[0]["t"]) if len(rows) > 1 else 0,
        "v2_requests": len(v2_rows),
        "v2_error_requests": len(v2_errors),
        "failed_requests_after_trigger": failed_after,
        "transport_errors_after_trigger": transport_errors,
        "max_v2_share_pct": max_v2_share(rows, trigger) * 100,
        "clock_offset_ms": offset_seconds * 1000,
        "trigger_time": trigger,
        "first_v2_time": first_v2,
        "last_v2_time": last_v2,
        "first_v2_error_time": first_v2_error,
        "detection_time": detection,
        "rollback_start_time": rollback,
    }

    if first_v2 is not None:
        result["trigger_to_first_v2_s"] = first_v2 - trigger
    if first_v2_error is not None:
        result["trigger_to_first_v2_error_s"] = first_v2_error - trigger
    if first_v2 is not None and last_v2 is not None:
        result["v2_exposure_window_s"] = last_v2 - first_v2
        result["trigger_to_last_v2_s"] = last_v2 - trigger
    if detection is not None:
        result["trigger_to_detection_s"] = detection - trigger
    if rollback is not None:
        result["trigger_to_rollback_start_s"] = rollback - trigger
    if detection is not None and first_v2_error is not None:
        result["first_error_to_detection_s"] = detection - first_v2_error
    if rollback is not None and last_v2 is not None:
        result["rollback_start_to_last_v2_s"] = last_v2 - rollback
    result.update(COST_MODEL[arm])
    pod_samples = pod_samples or []
    if pod_samples:
        peak_total = max(sample["total"] for sample in pod_samples)
        peak_ready = max(sample["ready"] for sample in pod_samples)
        baseline = next((sample["total"] for sample in pod_samples if sample["total"] > 0), 0)
        result["baseline_pod_count"] = baseline
        result["peak_pod_count"] = peak_total
        result["peak_ready_pod_count"] = peak_ready
        result["measured_peak_capacity_vs_serving"] = peak_total / SERVING_REPLICAS[arm]
    return result


def run_one(arm, run_index, args):
    spec = ARMS[arm]
    namespace = spec["namespace"]
    print(f"run {run_index}: {arm}")
    apply_arm_baseline(arm)
    create_loadgen(namespace, spec["service"], args.duration, args.rps)

    rows = []
    pod_samples = []
    stop_event = threading.Event()
    pod_stop_event = threading.Event()
    stream, stream_thread = start_log_stream(namespace, rows, stop_event)
    pod_thread = start_pod_sampler(namespace, pod_samples, pod_stop_event)
    offset = 0.0
    try:
        wait_for(lambda: len(rows) >= 10, 20, description="baseline load responses")
        offset = estimate_clock_offset(namespace)
        time.sleep(args.baseline_seconds)
        events = {"trigger_host": time.time()}
        trigger_bad_release(arm)
        if arm in {"rolling", "bluegreen"}:
            events["detection_host"] = wait_for_manual_detection(rows, offset)
            events["rollback_host"] = time.time()
            rollback_manual(arm)
        else:
            aborted_at = wait_for_canary_abort(namespace)
            events["detection_host"] = aborted_at - offset
            events["rollback_host"] = events["detection_host"]

        deadline = time.monotonic() + args.duration + 15
        while time.monotonic() < deadline:
            phase = kubectl("-n", namespace, "get", "pod", "loadgen", "-o", "jsonpath={.status.phase}", check=False)
            if phase.returncode == 0 and phase.stdout.strip() in {"Succeeded", "Failed"}:
                break
            time.sleep(0.5)
    finally:
        stop_event.set()
        pod_stop_event.set()
        pod_thread.join(timeout=2)
        try:
            stream.terminate()
        except Exception:
            pass
        stream_thread.join(timeout=2)

    full_rows, comments, raw_log = fetch_full_logs(namespace)
    analysis = analyze_rows(full_rows, events, offset, arm, run_index, pod_samples)
    analysis["loadgen_comments"] = comments

    raw_dir = ROOT / "results" / "raw"
    raw_dir.mkdir(parents=True, exist_ok=True)
    raw_prefix = Path(args.output).name
    (raw_dir / f"{raw_prefix}-{arm}-run-{run_index}.log").write_text(raw_log, encoding="utf-8")
    (raw_dir / f"{raw_prefix}-{arm}-run-{run_index}-pods.json").write_text(json.dumps(pod_samples, indent=2), encoding="utf-8")

    if not args.keep_namespaces:
        kubectl("delete", "namespace", namespace, "--wait=true", "--timeout=90s", check=False)
    return analysis


def aggregate(results):
    keys = [
        "v2_requests",
        "v2_error_requests",
        "failed_requests_after_trigger",
        "max_v2_share_pct",
        "trigger_to_first_v2_s",
        "trigger_to_first_v2_error_s",
        "first_error_to_detection_s",
        "trigger_to_detection_s",
        "trigger_to_rollback_start_s",
        "rollback_start_to_last_v2_s",
        "trigger_to_last_v2_s",
        "v2_exposure_window_s",
        "peak_pod_count",
        "measured_peak_capacity_vs_serving",
    ]
    summary = {}
    for arm in ARMS:
        arm_rows = [row for row in results if row["arm"] == arm]
        if not arm_rows:
            continue
        summary[arm] = {"runs": len(arm_rows)}
        for key in keys:
            values = [row[key] for row in arm_rows if isinstance(row.get(key), (int, float))]
            if values:
                ordered = sorted(values)
                quartiles = statistics.quantiles(ordered, n=4, method="inclusive") if len(ordered) >= 4 else [None, None, None]
                summary[arm][key] = {
                    "median": statistics.median(ordered),
                    "mean": statistics.mean(ordered),
                    "min": min(ordered),
                    "max": max(ordered),
                    "q1": quartiles[0],
                    "q3": quartiles[2],
                    "iqr": (quartiles[2] - quartiles[0]) if quartiles[0] is not None else None,
                }
    return summary


def write_results(results, output_stem):
    output = Path(output_stem)
    output.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "metadata": {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "cluster": "kind",
            "kind_version": "0.33.0",
            "kubernetes_node_image": NODE_IMAGE,
            "argo_rollouts_version": ARGO_VERSION,
            "prometheus_version": "v3.16.0",
            "app_image": APP_IMAGE,
            "failure_injection": "every third request per bad pod returns HTTP 500",
            "traffic": "in-cluster Python load generator, 30 rps default",
            "detection_model": "rolling and blue-green use the same scripted 5s success-rate window, evaluated every 2s, two consecutive failures; canary uses Argo Rollouts background analysis with the same threshold and failure limit against Prometheus",
            "manual_intervention": "rolling and blue-green rollback is scripted after detection; it is a technical lower bound, not a human incident-response estimate",
            "empty_series_behavior": "the canary AnalysisTemplate treats an empty Prometheus series as successful during startup; production analyses should distinguish missing traffic from broken monitoring",
            "clock_resolution_note": "small negative rollback_start_to_last_v2_s values are clock/event-ordering artifacts near zero and are preserved as measured",
            "scope": "stateless HTTP service in a local kind cluster; timings are relative control-loop measurements, not production predictions",
        },
        "summary": aggregate(results),
        "runs": results,
    }
    output.with_suffix(".json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    fieldnames = sorted({key for row in results for key in row if key != "loadgen_comments"})
    with output.with_suffix(".csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in results:
            writer.writerow({key: row.get(key, "") for key in fieldnames})


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--duration", type=float, default=24)
    parser.add_argument("--baseline-seconds", type=float, default=5)
    parser.add_argument("--rps", type=float, default=30)
    parser.add_argument("--kind-bin")
    parser.add_argument("--skip-build", action="store_true")
    parser.add_argument("--skip-setup", action="store_true")
    parser.add_argument("--keep-namespaces", action="store_true")
    parser.add_argument("--arms", default="rolling,bluegreen,canary")
    parser.add_argument("--output", default=str(ROOT / "results" / "deployment-strategies-measurements"))
    return parser.parse_args()


def main():
    args = parse_args()
    if not args.skip_setup:
        ensure_cluster(args)
        ensure_platform()

    results = []
    selected = [arm.strip() for arm in args.arms.split(",") if arm.strip()]
    for run_index in range(1, args.runs + 1):
        for arm in selected:
            if arm not in ARMS:
                raise ValueError(f"unknown arm {arm}")
            results.append(run_one(arm, run_index, args))
            write_results(results, args.output)
    write_results(results, args.output)
    print(f"wrote {args.output}.json and .csv")


if __name__ == "__main__":
    main()
