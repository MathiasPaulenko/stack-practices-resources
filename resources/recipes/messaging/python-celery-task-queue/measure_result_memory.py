#!/usr/bin/env python3
"""
measure_result_memory.py — Real measurement of result-backend memory growth.

Enqueues N trivial tasks through a real Celery worker backed by Redis, once
with results enabled and once with ignore_result=True, and records Redis
key counts and memory usage before/after each arm. Writes the verbatim
redis-cli-style evidence into result-memory-results.json.

Runs inside the companion Docker lab; expects REDIS_HOST to point at a
reachable Redis server.
"""
import json
import os
import subprocess
import time

import redis

REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")
N_TASKS = 2000
RESULT_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "result-memory-results.json")


def redis_client(db: int = 0) -> redis.Redis:
    return redis.Redis(host=REDIS_HOST, port=6379, db=db, decode_responses=True)


def snapshot() -> dict:
    backend = redis_client(1)
    info = backend.info("memory")
    return {
        "dbsize": backend.dbsize(),
        "used_memory": info["used_memory"],
        "used_memory_human": info["used_memory_human"],
    }


def start_worker() -> subprocess.Popen:
    env = dict(os.environ, REDIS_HOST=REDIS_HOST)
    cmd = [
        "celery", "-A", "bench_tasks", "worker",
        "--loglevel=warning", "--concurrency=4", "-n", "membench@%h",
    ]
    log = open(os.devnull, "w")
    proc = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, env=env, cwd=os.path.dirname(os.path.abspath(__file__)))
    proc._log_file = log
    return proc


def wait_for_worker(timeout: float = 30.0) -> None:
    from bench_tasks import app

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if app.control.inspect(timeout=1).ping():
                return
        except Exception:
            pass
        time.sleep(0.5)
    raise TimeoutError("worker did not come up")


def drain_tasks(task, n: int, timeout: float = 120.0) -> None:
    for i in range(n):
        task.apply_async(args=(i,))
    backend = redis_client(1)
    if task.ignore_result:
        # No result keys are ever written; drain is complete when the broker
        # queue is empty and stays empty for a moment.
        deadline = time.time() + timeout
        while time.time() < deadline:
            if redis_client(0).llen("celery") == 0:
                time.sleep(2.0)
                if redis_client(0).llen("celery") == 0:
                    return
            time.sleep(0.3)
        raise TimeoutError("broker queue did not drain")
    deadline = time.time() + timeout
    while time.time() < deadline:
        if len(backend.keys("celery-task-meta-*")) >= n:
            return
        time.sleep(0.3)
    raise TimeoutError("results did not accumulate in time")


def stop_worker(proc: subprocess.Popen) -> None:
    proc.terminate()
    try:
        proc.wait(timeout=10)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=10)
    proc._log_file.close()


def main() -> None:
    import celery as celery_pkg
    from bench_tasks import tiny_task, tiny_task_no_result

    output = {
        "metadata": {
            "date": time.strftime("%Y-%m-%d"),
            "celery_version": celery_pkg.__version__,
            "redis_version": redis_client(0).info("server")["redis_version"],
            "tasks_per_arm": N_TASKS,
            "measurement": "redis INFO memory + DBSIZE on backend DB 1 before/after each arm",
        },
        "arms": {},
    }

    proc = start_worker()
    try:
        wait_for_worker()
        for arm_name, task in (("with_results", tiny_task), ("ignore_result", tiny_task_no_result)):
            redis_client(0).flushall()
            time.sleep(0.5)
            before = snapshot()
            print(f"arm {arm_name}: enqueueing {N_TASKS} tasks...", flush=True)
            drain_tasks(task, N_TASKS)
            after = snapshot()
            output["arms"][arm_name] = {"before": before, "after": after}
            print(f"  -> before {before} / after {after}", flush=True)
    finally:
        stop_worker(proc)

    with open(RESULT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2)
    print(f"dataset written to {RESULT_PATH}", flush=True)


if __name__ == "__main__":
    main()
