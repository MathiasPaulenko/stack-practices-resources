# Hardened Python Celery and Redis Task Queue — Companion Files

Runnable production files accompanying the recipe
[Distribute Background Tasks with Python Celery and Redis](https://stackpractices.com/recipes/python-celery-task-queue/).

| File | Purpose |
| --- | --- |
| `celery_app.py` | Production Celery app: Redis broker DB 0, backend DB 1, `visibility_timeout=43200`, `worker_prefetch_multiplier=1`, `acks_late=True`, task annotations for retries, and Beat schedules. |
| `tasks.py` | Production task definitions: `send_email` with exponential backoff and jitter, `process_audit_log` with `ignore_result=True`, `generate_report`, `send_report_email` (chain target), and `summarize_reports` (chord callback). |
| `test_workflow.py` | Standalone verification test suite running in eager mode: validates Celery configuration flags, task execution, sequential chains, and parallel chords. |
| `simulate_prefetch_benchmark.py` | Discrete-event benchmark verifying the latency impact of `worker_prefetch_multiplier=4` vs `worker_prefetch_multiplier=1`. |

## Quick Start

### 1. Install dependencies and start Redis

```bash
pip install 'celery[redis]' flower
docker run -d --name redis-celery -p 6379:6379 redis:alpine
```

### 2. Run the verification test suite

```bash
python test_workflow.py
```

### 3. Run the prefetch starvation benchmark

```bash
python simulate_prefetch_benchmark.py
```

### 4. Start Worker and Beat in production

```bash
# Start worker with fair scheduling and concurrency=4.
# The -Q list is required: tasks are routed to named queues and a worker
# only consumes the queues it is explicitly assigned.
celery -A celery_app worker --loglevel=info --concurrency=4 -O fair -Q celery,notifications,reports,bulk

# Start Beat scheduler (run on exactly ONE node)
celery -A celery_app beat --loglevel=info

# Launch Flower monitoring dashboard
celery -A celery_app flower --port=5555
```
