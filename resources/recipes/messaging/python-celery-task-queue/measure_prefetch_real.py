#!/usr/bin/env python3
"""
measure_prefetch_real.py — Real measurement of Celery prefetch hoarding.

Two experiments against a real Celery 5.7 worker pool backed by real Redis:

1. single_instance: one worker instance (--concurrency=4) drains the batch
   with prefetch=4 vs prefetch=1. Control experiment — inside one instance
   the parent's shared outbound buffer assigns prefetched messages to
   whichever child process becomes free, so no starvation is expected.

2. scale_out: worker A runs alone when the burst lands; worker B joins 0.5s
   later (autoscaler / second pod reacting to the burst). With prefetch=4,
   instance A hoards up to prefetch_multiplier x concurrency = 16 messages in
   private memory before B exists — invisible to B no matter how idle it is.

Tasks record their own execution windows and worker node identity; results
are collected from the Redis backend and written to
prefetch-real-results.json.

Designed to run inside the companion Docker lab (see README); expects
REDIS_HOST to point at a reachable Redis 7+ server.
"""
import json
import os
import statistics
import subprocess
import time

import redis

REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")
RUNS_PER_SCENARIO = 3
CONCURRENCY = 4
SCALE_OUT_DELAY = 0.5
RESULT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "prefetch-real-results.json")
LAB_DIR = os.path.dirname(os.path.abspath(__file__))

# Same interleaved batch as the retired discrete-event simulation: 4 long
# (2.0s) and 16 short (0.05s), matching mixed production traffic.
WORKLOAD_SINGLE = (
    [("L1", "long", 2.0), ("S1", "short", 0.05), ("S2", "short", 0.05), ("S3", "short", 0.05)]
    + [("L2", "long", 2.0), ("S4", "short", 0.05), ("S5", "short", 0.05), ("S6", "short", 0.05)]
    + [("L3", "long", 2.0), ("S7", "short", 0.05), ("S8", "short", 0.05), ("S9", "short", 0.05)]
    + [("L4", "long", 2.0), ("S10", "short", 0.05), ("S11", "short", 0.05), ("S12", "short", 0.05)]
    + [("S13", "short", 0.05), ("S14", "short", 0.05), ("S15", "short", 0.05), ("S16", "short", 0.05)]
)

# Scale-out experiment: long tasks clog instance A first (8.0s each — batch
# jobs like video transcodes or heavy report generation), then a burst of
# shorts lands while A cannot execute anything new.
WORKLOAD_LONGS = [("L1", "long", 8.0), ("L2", "long", 8.0), ("L3", "long", 8.0), ("L4", "long", 8.0)]
WORKLOAD_SHORTS = [(f"S{i}", "short", 0.05) for i in range(1, 17)]

SCENARIOS = {
    "prefetch_4": {"prefetch": "4", "fair": False},
    "prefetch_1_fair": {"prefetch": "1", "fair": True},
}


def redis_client(db: int = 0) -> redis.Redis:
    return redis.Redis(host=REDIS_HOST, port=6379, db=db, decode_responses=True)


def flush_all() -> None:
    redis_client(0).flushall()


def start_worker(scenario: dict, node: str, log_path: str, queues: str | None = None) -> subprocess.Popen:
    env = dict(os.environ, BENCH_PREFETCH=scenario["prefetch"], REDIS_HOST=REDIS_HOST)
    cmd = [
        "celery", "-A", "bench_tasks", "worker",
        "--loglevel=info", f"--concurrency={CONCURRENCY}", "-n", node,
    ]
    if queues:
        cmd += ["-Q", queues]
    if scenario["fair"]:
        cmd += ["-O", "fair"]
    log = open(log_path, "w", encoding="utf-8")
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env, cwd=LAB_DIR)
    proc._log_file = log
    return proc


def wait_until_ready(log_path: str, timeout: float = 30.0) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with open(log_path, encoding="utf-8", errors="replace") as f:
                if "ready." in f.read():
                    return
        except FileNotFoundError:
            pass
        time.sleep(0.25)
    raise TimeoutError(f"worker did not report ready within timeout ({log_path})")


def stop_worker(proc: subprocess.Popen) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
    proc._log_file.close()


def enqueue_batch(workload) -> None:
    from bench_tasks import timed_task

    for label, kind, duration in workload:
        enqueued_at = time.time()
        timed_task.apply_async(args=(label, kind, duration, enqueued_at))


def collect_results(expected: int, timeout: float = 45.0) -> list:
    backend = redis_client(1)
    deadline = time.time() + timeout
    while time.time() < deadline:
        keys = backend.keys("celery-task-meta-*")
        if len(keys) >= expected:
            break
        time.sleep(0.2)
    keys = backend.keys("celery-task-meta-*")
    tasks = []
    for key in keys:
        envelope = json.loads(backend.get(key))
        if envelope.get("status") != "SUCCESS":
            continue
        payload = envelope["result"]
        if isinstance(payload, dict) and "label" in payload:
            tasks.append(payload)
    return tasks


def summarize(tasks: list) -> dict:
    first_enqueue = min(t["enqueued_at"] for t in tasks)
    drain = max(t["finished_at"] for t in tasks) - first_enqueue
    for t in tasks:
        t["wait"] = t["started_at"] - t["enqueued_at"]
    short_waits = sorted(t["wait"] for t in tasks if t["kind"] == "short")
    per_node = {}
    for t in tasks:
        node = t.get("worker_node", "unknown").split("@")[0] or "unknown"
        per_node[node] = per_node.get(node, 0) + 1
    return {
        "drain": round(drain, 3),
        "short_p50_wait": round(statistics.median(short_waits), 3),
        "short_max_wait": round(max(short_waits), 3),
        "tasks_per_node": per_node,
    }


def run_single_instance(scenario: dict, run_index: int) -> dict:
    flush_all()
    log_path = os.path.join(LAB_DIR, f"worker-single-{scenario['prefetch']}-run{run_index}.log")
    if os.path.exists(log_path):
        os.remove(log_path)
    proc = start_worker(scenario, "singleA@%h", log_path)
    try:
        wait_until_ready(log_path)
        enqueue_batch(WORKLOAD_SINGLE)
        tasks = collect_results(len(WORKLOAD_SINGLE))
    finally:
        stop_worker(proc)
    if len(tasks) != len(WORKLOAD_SINGLE):
        raise RuntimeError(f"expected {len(WORKLOAD_SINGLE)} task results, got {len(tasks)}")
    return {"run": run_index, **summarize(tasks), "tasks": sorted(tasks, key=lambda t: t["enqueued_at"])}


def run_scale_out(scenario: dict, run_index: int) -> dict:
    """Instance A is alone when 4 long batch jobs (8s) clog all its children;
    a burst of 16 shorts lands next, and only then instance B joins the queue
    (via broadcast add_consumer — instant, no boot noise). Whatever A has
    hoarded into its prefetch buffer by then is invisible to B forever.
    """
    from bench_tasks import app as bench_app

    flush_all()
    log_a = os.path.join(LAB_DIR, f"worker-scaleoutA-{scenario['prefetch']}-run{run_index}.log")
    log_b = os.path.join(LAB_DIR, f"worker-scaleoutB-{scenario['prefetch']}-run{run_index}.log")
    for p in (log_a, log_b):
        if os.path.exists(p):
            os.remove(p)
    proc_a = start_worker(scenario, "scaleA@%h", log_a)
    proc_b = start_worker(scenario, "scaleB@%h", log_b, queues="standby")
    try:
        wait_until_ready(log_a)
        wait_until_ready(log_b)
        enqueue_batch(WORKLOAD_LONGS)
        time.sleep(0.3)
        enqueue_batch(WORKLOAD_SHORTS)
        bench_app.control.add_consumer("celery")
        expected = len(WORKLOAD_LONGS) + len(WORKLOAD_SHORTS)
        tasks = collect_results(expected, timeout=60.0)
    finally:
        stop_worker(proc_a)
        stop_worker(proc_b)
    if len(tasks) != expected:
        raise RuntimeError(f"expected {expected} task results, got {len(tasks)}")
    return {"run": run_index, **summarize(tasks), "tasks": sorted(tasks, key=lambda t: t["enqueued_at"])}


def aggregate(runs: list) -> dict:
    return {
        "drain_median": round(statistics.median(r["drain"] for r in runs), 3),
        "short_p50_wait_median": round(statistics.median(r["short_p50_wait"] for r in runs), 3),
        "short_max_wait_median": round(statistics.median(r["short_max_wait"] for r in runs), 3),
    }


def main() -> None:
    import celery as celery_pkg

    redis_version = redis_client(0).info("server")["redis_version"]
    output = {
        "metadata": {
            "date": time.strftime("%Y-%m-%d"),
            "celery_version": celery_pkg.__version__,
            "redis_version": redis_version,
            "runs_per_scenario": RUNS_PER_SCENARIO,
            "concurrency_per_instance": CONCURRENCY,
            "scale_out_delay_sec": SCALE_OUT_DELAY,
            "workload": "single_instance: 4 long (2.0s) + 16 short (0.05s) interleaved L,S,S,S x4 then S,S,S,S; scale_out: 4 long (8.0s) clog instance A first, then 16 short (0.05s) burst before instance B joins",
            "measurement": "execution windows recorded inside task bodies; wait = started_at - enqueued_at; drain = last finished_at - first enqueued_at",
        },
        "experiments": {},
    }
    for experiment, runner in (("single_instance", run_single_instance), ("scale_out", run_scale_out)):
        output["experiments"][experiment] = {}
        for name, scenario in SCENARIOS.items():
            runs = []
            for i in range(RUNS_PER_SCENARIO):
                print(f"{experiment}/{name} run {i + 1}/{RUNS_PER_SCENARIO}...", flush=True)
                runs.append(runner(scenario, i + 1))
            output["experiments"][experiment][name] = {"runs": runs, "aggregates": aggregate(runs)}
            print(f"  -> {output['experiments'][experiment][name]['aggregates']}", flush=True)
            print(f"  -> tasks per node: {runs[-1]['tasks_per_node']}", flush=True)

    with open(RESULT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"dataset written to {RESULT_PATH}", flush=True)


if __name__ == "__main__":
    main()
