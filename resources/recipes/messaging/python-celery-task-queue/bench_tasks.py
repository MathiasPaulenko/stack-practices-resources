# bench_tasks.py — Minimal Celery app for the real prefetch measurement.
#
# The worker-side timestamps are recorded INSIDE the task body: Celery's own
# "received" log line fires at prefetch time, not at execution time, so the
# only truthful execution window is the one the task measures itself.
import os
import time

from celery import Celery

REDIS_HOST = os.environ.get("REDIS_HOST", "localhost")

app = Celery(
    "bench",
    broker=f"redis://{REDIS_HOST}:6379/0",
    backend=f"redis://{REDIS_HOST}:6379/1",
)
app.conf.worker_prefetch_multiplier = int(os.environ.get("BENCH_PREFETCH", "4"))
app.conf.result_expires = 3600
# Match the production harness: with acks_late, executing tasks keep occupying
# prefetch slots — which is exactly what bounds the hoarding this lab measures.
app.conf.task_acks_late = True


@app.task(bind=True)
def timed_task(self, label: str, kind: str, duration: float, enqueued_at: float) -> dict:
    started = time.time()
    time.sleep(duration)
    finished = time.time()
    return {
        "label": label,
        "kind": kind,
        "enqueued_at": enqueued_at,
        "started_at": started,
        "finished_at": finished,
        "worker_pid": os.getpid(),
        "worker_node": self.request.hostname or "",
    }


@app.task
def tiny_task(n: int) -> int:
    return n


@app.task(ignore_result=True)
def tiny_task_no_result(n: int) -> int:
    return n
