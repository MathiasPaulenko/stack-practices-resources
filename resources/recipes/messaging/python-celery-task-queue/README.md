# Hardened Python Celery and Redis Task Queue — Companion Files

Runnable production files accompanying the recipe
[Distribute Background Tasks with Python Celery and Redis](https://stackpractices.com/recipes/python-celery-task-queue/).

| File | Purpose |
| --- | --- |
| `celery_app.py` | Production Celery app: Redis broker DB 0, backend DB 1, `visibility_timeout=43200`, `worker_prefetch_multiplier=1`, `acks_late=True`, task annotations for retries, and Beat schedules. |
| `tasks.py` | Production task definitions: `send_email` with exponential backoff and jitter, `process_audit_log` with `ignore_result=True`, `generate_report`, `send_report_email` (chain target), and `summarize_reports` (chord callback). |
| `test_workflow.py` | Standalone verification test suite running in eager mode: validates Celery configuration flags, task execution, sequential chains, and parallel chords. |
| `bench_tasks.py` | Minimal Celery app for the measurement lab: tasks record their own execution windows and worker node identity inside the task body. |
| `measure_prefetch_real.py` | Real prefetch hoarding measurement: runs the batch through live Celery workers backed by Redis and writes `prefetch-real-results.json`. Two experiments — single-instance control (no starvation inside one worker) and clogged-instance scale-out (the real hoarding hazard). |
| `measure_result_memory.py` | Real result-backend memory measurement: 2,000 tasks with results vs `ignore_result=True`, writing `result-memory-results.json`. |
| `prefetch-real-results.json` | Versioned dataset of the prefetch measurement (median of 3 runs per scenario, Celery 5.7.0, Redis 8.12). |
| `result-memory-results.json` | Versioned dataset of the memory measurement (336 bytes per result key, zero growth with `ignore_result`). |
| `render_prefetch_svgs.py` | Regenerates the hoarding timeline SVGs (desktop/mobile, EN/ES) strictly from the dataset — zero hardcoded measurement literals. |
| `capture_tasks.py` | Evidence-capture support module (not production harness): imports every production task and adds `exploding_report`, the deliberately failing task used in the chord-failure experiment. |
| `capture_live_evidence.py` | Captures verbatim command output from a live deployment (backlog lengths, `inspect active`/`reserved`, result-key counts, chord failure states and worker log lines) into `results/live-capture.json`. Runs inside the Docker lab. |
| `render_live_gifs.py` | Regenerates the animated terminal replays (`celery-redis-inspection-live*.gif`, `celery-chord-failure-live*.gif`, EN/ES) strictly from `results/live-capture.json`, with an ffmpeg lossless inter-frame optimization pass. |
| `results/live-capture.json` | Versioned verbatim capture dataset: real stdout of every command shown in the replays. |
| `results/celery-flower-dashboard.png` / `results/celery-flower-tasks.png` | Real Flower captures of this harness running in Docker with task events enabled — the task history shows the failed chord's red `exploding_report` row. |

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

### 3. Reproduce the prefetch hoarding measurement (Docker lab)

```bash
docker network create celery-bench-net
docker run -d --name bench-redis --network celery-bench-net redis:alpine
docker run -d --name bench-lab --network celery-bench-net -v "%cd%:/lab" python:3.13-alpine sleep infinity
docker exec bench-lab pip install 'celery[redis]'
docker exec -e REDIS_HOST=bench-redis bench-lab python /lab/measure_prefetch_real.py
docker exec -e REDIS_HOST=bench-redis bench-lab python /lab/measure_result_memory.py
```

The measurement scripts write `prefetch-real-results.json` and
`result-memory-results.json`; `python render_prefetch_svgs.py` rebuilds the
timeline SVGs from the dataset.

### 3b. Reproduce the live terminal captures

With the same lab running, the evidence capture boots a worker with `-E`
(task events for Flower), drives real workloads and records verbatim output:

```bash
docker exec bench-lab python /lab/capture_live_evidence.py
python render_live_gifs.py   # host-side: needs Pillow and ffmpeg
```

Flower itself is one command against the same broker
(`celery -A celery_app flower --port=5555`); the PNG captures in `results/`
were taken with a batch of chains and chords plus one deliberately failing
chord in flight.

Note: the retired `simulate_prefetch_benchmark.py` was removed after the real
measurement falsified its model — inside one worker instance prefetched
messages are not pinned to child processes, so the starvation it simulated
does not exist in Celery 5.x. The hoarding hazard is cross-instance, and only
the live measurement captures it.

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
