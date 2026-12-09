# asyncio.Semaphore fan-out control lab

Companion code for the [StackPractices recipe](https://stackpractices.com/recipes/python-asyncio-semaphore-rate-limiting/).

This is not a collection of simulated semaphore snippets. It is a local client/server harness that measures what changes when the same workload is controlled with no limit, `asyncio.Semaphore`, `aiohttp.TCPConnector`, a strict `aiolimiter.AsyncLimiter`, and a bounded queue/worker pool.

## Requirements

- Python 3.11+
- Dependencies in `requirements.txt`
- No external API or network service is called; the servers are local `aiohttp` processes on `127.0.0.1`

## Run the whole lab

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python run_all.py
python make_charts.py
```

The run takes under a minute on a typical desktop. Most of that time is intentional: the strict rate limiter paces starts instead of completing the batch as fast as possible.

`python semaphore_examples.py` runs a small smoke test of the canonical semaphore pattern without rerunning the full matrix.

## What gets measured

| Experiment | Script | Question |
|---|---|---|
| Control matrix | `control_experiment.py` | How do unlimited fan-out, semaphore, connector limit, strict rate limiter, combined limiter, and bounded queue differ for max in-flight requests, 429s, duration, throughput, acquisition wait, and task count? |
| Latency inversion | `latency_experiment.py` | Does a fixed semaphore still enforce the same start rate when endpoint latency moves from 50 ms to 200 ms? |
| Task creation memory | `memory_experiment.py` | Does a semaphore prevent `gather` from creating one task per input item? |
| Slow-host isolation | `per_host_experiment.py` | What happens to a fast endpoint when slow work is submitted first under one shared cap, per-host semaphores, or `TCPConnector(limit_per_host=5)`? |
| Permit conservation | `cancellation_experiment.py` | Do permits return after cancellation and exceptions? What happens with manual acquire, double release, and acquisition timeout? |

The raw request events are CSV files under `outputs/`; aggregated medians and ranges are JSON files. `outputs/run-log.txt` is the console output of the exact run committed here. `outputs/experiment-metadata.json` records Python, platform, dependency versions, and methodology.

## Generated evidence

`make_charts.py` reads the JSON summaries and raw event CSV, then generates the SVG charts in `outputs/charts/` in English and Spanish, desktop and mobile variants:

- `asyncio-semaphore-control-matrix*.svg`
- `asyncio-semaphore-rate-latency*.svg`
- `asyncio-semaphore-memory-tasks*.svg`
- `asyncio-semaphore-slow-host*.svg`
- `asyncio-semaphore-inflight-timeline*.svg`
- `asyncio-semaphore-acquire-wait*.svg`

The charts are reproducible artifacts, not hand-drawn illustrations.

## Interpretation caveats

These are local microbenchmarks. They are good for comparing mechanisms under controlled latency; they are not throughput promises for a production network. The strict limiter was configured with a target of 20 starts/second, but the observed rate on the Windows test machine was about 16 starts/second because of timer scheduling. That is acceptable for a rate limiter — it is an upper-bound control, not a throughput guarantee — and the measured values are the ones used in the article.

The memory experiment uses `tracemalloc`, so it measures Python object allocations tracked by the interpreter, not total RSS. The workload intentionally uses tiny units of work to isolate task and queue object creation.
