# Event Sourcing + CQRS Operations Lab

Companion laboratory for [Event Sourcing and CQRS: Operational Decision Guide](https://stackpractices.com/guides/complete-guide-event-sourcing-cqrs/).

This is not a copy-paste event-store implementation. It is a controlled harness used to measure the operational questions that decide whether event sourcing plus CQRS is worth adopting: replay cost, snapshot cadence, append latency, optimistic-concurrency retries, projection lag, rebuild time, and recovery after a projector crash.

## Contents

| Path | Purpose |
| --- | --- |
| `docker-compose.yml` | PostgreSQL 16.16 and KurrentDB 26.0.4 single-node services |
| `schema.sql` | Benchmark event store, snapshot sidecar, projection checkpoint, read model, and processed-event tables |
| `lab/workload.py` | Deterministic event payloads, stream folding, and snapshot cadence logic |
| `lab/stores.py` | PostgreSQL and KurrentDB adapters with expected-version appends |
| `lab/projection.py` | Checkpointed projection, idempotent consumer, crash simulation, and rebuild logic |
| `lab/measure.py` | Benchmark matrix, concurrency experiment, lag capture, transcripts, and datasets |
| `lab/render_figures.py` | Localized SVG evidence charts used by the guide |
| `lab/visual_crash_demo.py` | Progressive crash-recovery demo with a built-in correctness oracle |
| `scripts/event-sourcing-crash-terminal.tape` | Versioned VHS screenplay for the terminal capture |
| `scripts/render_crash_capture.py` | Capture pipeline: compose health check, fast oracle run, VHS render, MP4 optimization, poster extraction |
| `run_lab.py` | One-command reproduction entry point |
| `data/` | Measured CSV/JSON artifacts |
| `figures/` | Generated EN/ES desktop/mobile SVGs |
| `captures/` | Optimized terminal MP4 and poster frame for the crash experiment |
| `transcripts/` | Text transcript of the naive-versus-idempotent crash experiment |
| `tests/` | Unit tests for deterministic payloads, folding, cadence math, statistics, figures, and the visual crash oracle |

## Quick start

```bash
docker compose up -d
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest tests
python run_lab.py --quick
```

Use the full matrix for the published dataset:

```bash
python run_lab.py
```

Regenerate the terminal evidence capture with the services healthy and VHS/ffmpeg on PATH:

```bash
python scripts/render_crash_capture.py
```

On Windows, run it from Git Bash so the tape's `Set Shell "bash"` resolves to Git Bash rather than another bash launcher.

For a clean reproduction from empty databases, recreate the compose volumes first:

```bash
docker compose down -v
docker compose up -d
```

KurrentDB append operations are idempotent when event IDs are repeated. The harness therefore reuses complete benchmark streams, refuses partial benchmark streams, and gives ephemeral append/concurrency streams a per-run internal suffix. The suffix is not part of the published data.

## What is measured

- Stream replay for lengths 7, 123, 997, and 4,997 events.
- Small deterministic payloads (256 bytes) and medium payloads (2,048 bytes).
- No snapshot and snapshot cadences of 20, 100, and 500 events.
- PostgreSQL and KurrentDB expected-version append behavior.
- Concurrent writers that read the same version, conflict, and retry until convergence.
- A PostgreSQL read-model projector processing a live burst with batch size 100.
- Cold projection rebuilds for fixed backlogs with batch size 250.
- A crash after read-model writes but before the checkpoint write, comparing naive and idempotent recovery.

Replay measurements are warm-cache timings: each stream is read once before the timed repetitions. Append and concurrency measurements use fresh streams. Exact machine, client, Docker, and image versions are in `data/methodology.json`; seeds and matrix constants are in `data/manifest.json`.

## Dataset map

| Artifact | Meaning |
| --- | --- |
| `data/replay-runs.csv` | Every timed replay repetition |
| `data/replay-latency.csv` | Median/p95 replay load time by backend, payload, stream length, and cadence |
| `data/snapshot-sensitivity.csv` | Derived latency-budget sensitivity and read reduction for snapshot thresholds |
| `data/append-runs.csv` | Every single-event append timing |
| `data/append-latency.csv` | Append latency summary by backend |
| `data/concurrency-conflicts.csv` | Conflict and retry counts for two and eight competing writers |
| `data/projection-lag.csv` | Sampled lag while writer and projector run concurrently |
| `data/projection-lag-meta.json` | Burst size, writer finish time, batch size, and catch-up time |
| `data/rebuild-times.csv` | Cold rebuild timings and throughput |
| `data/crash-comparison.json` | Structured naive/idempotent crash outcomes |
| `transcripts/projection-crash.txt` | Human-readable transcript of the same crash experiment |

## Scope limits

The services are local, insecure, single-node containers. The projection experiment intentionally uses one PostgreSQL read-model harness so crash and checkpoint semantics are comparable; it is not a KurrentDB projection-engine benchmark. Snapshots are stored in the same PostgreSQL sidecar for both event-store backends to keep the snapshot format constant. Absolute timings include the local Docker networking boundary and are machine-dependent. Use the measured shapes, ratios, and failure modes inside this harness rather than treating the numbers as production capacity promises.
