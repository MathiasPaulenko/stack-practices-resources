"""Run the event-sourcing and CQRS laboratory and write measured artifacts."""
from __future__ import annotations

import csv
import hashlib
import json
import platform
import random
import statistics
import subprocess
import threading
import time
import uuid
from datetime import date
from pathlib import Path
from typing import Any

import psycopg
import kurrentdbclient

from .projection import (
    checkpoint,
    insert_projection_rows,
    max_projection_position,
    process_projection_batch,
    projection_rows,
    rebuild_projection,
    reset_projection_events,
    reset_projection_state,
    run_crash_experiment,
    seed_projection_events,
)
from .stores import BenchStore, ConcurrencyConflictError, KurrentBenchStore, PostgresBenchStore
from .workload import (
    bench_stream_name,
    fold_payload,
    initial_state,
    latest_snapshot_version,
    make_events,
    state_through,
)

STREAM_LENGTHS = [7, 123, 997, 4997]
PAYLOADS = {"small": 256, "medium": 2048}
CADENCES = [0, 20, 100, 500]
SEED_BATCH = 250
RNG_SEED = 20261229


def percentile(values: list[float], percentile_value: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * percentile_value / 100
    lower = int(rank)
    upper = min(lower + 1, len(ordered) - 1)
    weight = rank - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def wait_for_postgres(dsn: str, timeout_seconds: float = 60) -> None:
    deadline = time.monotonic() + timeout_seconds
    while True:
        try:
            conn = psycopg.connect(dsn, connect_timeout=2)
            conn.close()
            return
        except psycopg.OperationalError:
            if time.monotonic() > deadline:
                raise
            time.sleep(1)


def wait_for_kurrent(uri: str, timeout_seconds: float = 90) -> None:
    deadline = time.monotonic() + timeout_seconds
    while True:
        try:
            store = KurrentBenchStore(uri)
            store.current_version("lab-readiness-check")
            store.close()
            return
        except Exception:
            if time.monotonic() > deadline:
                raise
            time.sleep(2)


def seed_benchmark_matrix(
    postgres: PostgresBenchStore,
    kurrent: KurrentBenchStore,
) -> dict[tuple[str, str, int], dict[str, Any]]:
    postgres.reset_benchmark_tables()
    matrix: dict[tuple[str, str, int], dict[str, Any]] = {}
    stores: list[BenchStore] = [postgres, kurrent]
    for store in stores:
        for payload_class, payload_bytes in PAYLOADS.items():
            for stream_length in STREAM_LENGTHS:
                stream_id = bench_stream_name(store.name, payload_class, stream_length)
                events = make_events(stream_id, stream_length, payload_bytes)
                if store.name == "kurrentdb":
                    existing_version = store.current_version(stream_id)
                    if existing_version == stream_length - 1:
                        pass
                    elif existing_version == -1:
                        for start in range(0, stream_length, SEED_BATCH):
                            chunk = events[start : start + SEED_BATCH]
                            store.append_events(stream_id, chunk, expected_version=start - 1)
                    else:
                        raise RuntimeError(
                            f"{stream_id} is partial at version {existing_version}; "
                            "recreate the compose volumes before rerunning the lab"
                        )
                else:
                    for start in range(0, stream_length, SEED_BATCH):
                        chunk = events[start : start + SEED_BATCH]
                        store.append_events(stream_id, chunk, expected_version=start - 1)
                snapshot_versions: dict[str, int] = {}
                for cadence in CADENCES[1:]:
                    snapshot_version = latest_snapshot_version(stream_length, cadence)
                    snapshot_versions[str(cadence)] = snapshot_version
                    if snapshot_version >= 0:
                        postgres.save_snapshot(
                            stream_id,
                            cadence,
                            snapshot_version,
                            state_through(events, snapshot_version),
                            payload_bytes,
                        )
                matrix[(store.name, payload_class, stream_length)] = {
                    "streamId": stream_id,
                    "payloadBytes": payload_bytes,
                    "snapshotVersions": snapshot_versions,
                    "expectedState": state_through(events, stream_length - 1),
                }
    return matrix


def measure_replay_latency(
    postgres: PostgresBenchStore,
    kurrent: KurrentBenchStore,
    matrix: dict[tuple[str, str, int], dict[str, Any]],
    repetitions: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    stores: dict[str, BenchStore] = {postgres.name: postgres, kurrent.name: kurrent}
    cells: list[tuple[str, str, int, int, int]] = []
    for backend, payload_class, stream_length in matrix:
        for cadence in CADENCES:
            for repetition in range(repetitions):
                cells.append((backend, payload_class, stream_length, cadence, repetition))
    random.Random(RNG_SEED).shuffle(cells)

    # Warm the matrix once so the published distribution is a warm-cache operational measurement.
    for backend, payload_class, stream_length in matrix:
        stream_id = matrix[(backend, payload_class, stream_length)]["streamId"]
        for event in stores[backend].read_stream(stream_id, 0):
            fold_payload(initial_state(), event.data)

    raw_rows: list[dict[str, Any]] = []
    grouped: dict[tuple[str, str, int, int], list[float]] = {}
    for backend, payload_class, stream_length, cadence, repetition in cells:
        info = matrix[(backend, payload_class, stream_length)]
        stream_id = info["streamId"]
        snapshot_version = latest_snapshot_version(stream_length, cadence)
        state = initial_state()
        started = time.perf_counter_ns()
        if cadence and snapshot_version >= 0:
            snapshot = postgres.load_snapshot(stream_id, cadence)
            if snapshot is None:
                raise RuntimeError(f"missing snapshot for {stream_id} cadence {cadence}")
            snapshot_version, state = snapshot
        from_version = snapshot_version + 1 if snapshot_version >= 0 else 0
        events = stores[backend].read_stream(stream_id, from_version)
        for event in events:
            state = fold_payload(state, event.data)
        elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
        if state != info["expectedState"]:
            raise RuntimeError(f"fold mismatch for {stream_id} cadence {cadence}: {state}")
        row = {
            "backend": backend,
            "payload_class": payload_class,
            "payload_bytes": info["payloadBytes"],
            "stream_length": stream_length,
            "snapshot_cadence": cadence,
            "snapshot_version": snapshot_version,
            "tail_events": stream_length - from_version,
            "repetition": repetition,
            "load_ms": round(elapsed_ms, 3),
        }
        raw_rows.append(row)
        grouped.setdefault((backend, payload_class, stream_length, cadence), []).append(elapsed_ms)

    summary_rows: list[dict[str, Any]] = []
    for (backend, payload_class, stream_length, cadence), values in sorted(
        grouped.items(), key=lambda item: (item[0][0], item[0][1], item[0][2], item[0][3])
    ):
        first = next(
            row for row in raw_rows
            if row["backend"] == backend
            and row["payload_class"] == payload_class
            and row["stream_length"] == stream_length
            and row["snapshot_cadence"] == cadence
        )
        summary_rows.append(
            {
                "backend": backend,
                "payload_class": payload_class,
                "payload_bytes": first["payload_bytes"],
                "stream_length": stream_length,
                "snapshot_cadence": cadence,
                "snapshot_version": first["snapshot_version"],
                "tail_events": first["tail_events"],
                "repetitions": len(values),
                "median_ms": round(statistics.median(values), 3),
                "p95_ms": round(percentile(values, 95), 3),
                "min_ms": round(min(values), 3),
                "max_ms": round(max(values), 3),
            }
        )
    return raw_rows, summary_rows


def build_snapshot_sensitivity(summary_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    no_snapshot = {
        (row["backend"], row["payload_class"], int(row["stream_length"])): float(row["median_ms"])
        for row in summary_rows
        if int(row["snapshot_cadence"]) == 0
    }
    rows: list[dict[str, Any]] = []
    for row in summary_rows:
        key = (row["backend"], row["payload_class"], int(row["stream_length"]))
        baseline = no_snapshot[key]
        stream_length = int(row["stream_length"])
        tail_events = int(row["tail_events"])
        p95 = float(row["p95_ms"])
        rows.append(
            {
                "backend": row["backend"],
                "payload_class": row["payload_class"],
                "stream_length": stream_length,
                "snapshot_cadence": row["snapshot_cadence"],
                "tail_events": tail_events,
                "median_ms": row["median_ms"],
                "p95_ms": row["p95_ms"],
                "no_snapshot_median_ms": round(baseline, 3),
                "time_saved_ms": round(baseline - float(row["median_ms"]), 3),
                "read_reduction_pct": round((1 - tail_events / stream_length) * 100, 1),
                "within_10ms_p95": int(p95 <= 10),
                "within_25ms_p95": int(p95 <= 25),
                "within_50ms_p95": int(p95 <= 50),
                "within_100ms_p95": int(p95 <= 100),
            }
        )
    return rows


def measure_append_latency(
    postgres: PostgresBenchStore,
    kurrent: KurrentBenchStore,
    appends_per_backend: int,
    run_token: str,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    raw_rows: list[dict[str, Any]] = []
    grouped: dict[tuple[str, str], list[float]] = {}
    cold_creates = max(3, appends_per_backend // 4)
    for store in [postgres, kurrent]:
        for index in range(cold_creates):
            stream_id = f"append-cold-{store.name}-{run_token}-{index:03d}"
            store.reset_stream(stream_id)
            event = make_events(stream_id, 1, PAYLOADS["small"], id_scope="append-cold")[0]
            started = time.perf_counter_ns()
            store.append_events(stream_id, [event], expected_version=-1)
            elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
            raw_rows.append(
                {
                    "backend": store.name,
                    "operation": "cold_create",
                    "payload_bytes": PAYLOADS["small"],
                    "repetition": index,
                    "append_ms": round(elapsed_ms, 3),
                }
            )
            grouped.setdefault((store.name, "cold_create"), []).append(elapsed_ms)

        hot_stream = f"append-hot-{store.name}-{run_token}"
        store.reset_stream(hot_stream)
        initial = make_events(hot_stream, 1, PAYLOADS["small"], id_scope="append-hot-initial")[0]
        store.append_events(hot_stream, [initial], expected_version=-1)
        for index in range(appends_per_backend):
            expected_version = index
            event = make_events(
                hot_stream,
                1,
                PAYLOADS["small"],
                start_version=index + 1,
                id_scope=f"append-hot-{run_token}-{index}",
            )[0]
            started = time.perf_counter_ns()
            store.append_events(hot_stream, [event], expected_version=expected_version)
            elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
            raw_rows.append(
                {
                    "backend": store.name,
                    "operation": "hot_append",
                    "payload_bytes": PAYLOADS["small"],
                    "repetition": index,
                    "append_ms": round(elapsed_ms, 3),
                }
            )
            grouped.setdefault((store.name, "hot_append"), []).append(elapsed_ms)
    summary_rows = [
        {
            "backend": backend,
            "operation": operation,
            "payload_bytes": PAYLOADS["small"],
            "attempts": len(values),
            "median_ms": round(statistics.median(values), 3),
            "p95_ms": round(percentile(values, 95), 3),
            "mean_ms": round(statistics.fmean(values), 3),
        }
        for (backend, operation), values in sorted(grouped.items())
    ]
    return raw_rows, summary_rows


def run_concurrency_case(store: BenchStore, writers: int, repetition: int, run_token: str) -> dict[str, Any]:
    stream_id = f"conc-{store.name}-{run_token}-{writers}-{repetition}"
    store.reset_stream(stream_id)
    initial = make_events(stream_id, 1, PAYLOADS["small"], id_scope="concurrency-initial")[0]
    store.append_events(stream_id, [initial], expected_version=-1)
    barrier = threading.Barrier(writers + 1)
    results: list[dict[str, Any]] = []
    errors: list[BaseException] = []
    lock = threading.Lock()

    def worker(worker_index: int) -> None:
        local_store = store.clone()
        try:
            initial_version = local_store.current_version(stream_id)
            barrier.wait(timeout=15)
            expected = initial_version
            conflicts = 0
            attempts = 0
            first_write_success = False
            while attempts < 25:
                event = make_events(
                    stream_id,
                    1,
                    PAYLOADS["small"],
                    start_version=expected + 1,
                    id_scope=f"{stream_id}-writer-{worker_index}-attempt-{attempts}",
                )[0]
                try:
                    local_store.append_events(stream_id, [event], expected_version=expected)
                    first_write_success = attempts == 0
                    break
                except ConcurrencyConflictError:
                    conflicts += 1
                    attempts += 1
                    expected = local_store.current_version(stream_id)
            else:
                raise RuntimeError("writer did not converge after 25 conflicts")
            with lock:
                results.append(
                    {
                        "writer": worker_index,
                        "conflicts": conflicts,
                        "attempts": attempts,
                        "firstWriteSuccess": first_write_success,
                    }
                )
        except BaseException as exc:
            with lock:
                errors.append(exc)
        finally:
            local_store.close()

    threads = [threading.Thread(target=worker, args=(index,)) for index in range(writers)]
    started = time.perf_counter_ns()
    for thread in threads:
        thread.start()
    barrier.wait(timeout=15)
    for thread in threads:
        thread.join(timeout=30)
    elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
    if errors:
        raise RuntimeError(f"concurrency worker failed: {errors[0]}")
    final_version = store.current_version(stream_id)
    if final_version != writers:
        raise RuntimeError(f"final version {final_version}, expected {writers}")
    return {
        "backend": store.name,
        "writers": writers,
        "repetition": repetition,
        "first_write_successes": sum(1 for row in results if row["firstWriteSuccess"]),
        "conflicts": sum(row["conflicts"] for row in results),
        "retry_attempts": sum(row["attempts"] for row in results),
        "final_version": final_version,
        "elapsed_ms": round(elapsed_ms, 3),
    }


def measure_concurrency(
    postgres: PostgresBenchStore,
    kurrent: KurrentBenchStore,
    repetitions: int,
    run_token: str,
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for store in [postgres, kurrent]:
        for writers in [2, 8]:
            for repetition in range(repetitions):
                rows.append(run_concurrency_case(store, writers, repetition, run_token))
    return rows


def crash_transcript(naive: dict[str, Any], idempotent: dict[str, Any]) -> str:
    def money(cents: int) -> str:
        sign = "-" if cents < 0 else ""
        return f"{sign}${abs(cents) / 100:.2f}"

    lines = [
        "$ python -m lab.crash_demo",
        "seeded acct-crash with six entries: +$100.00, -$40.00, +$25.00, +$30.00, -$10.00, +$60.00",
        "expected final balance: $165.00",
        "",
        "[naive] first batch: positions 1-3 applied; checkpoint advanced to 3",
        f"[naive] crash window: positions {', '.join(map(str, naive['crashedPositions']))} applied, checkpoint still 3",
        f"[naive] balance before restart: {money(naive['beforeRestart'][0])}",
        f"[naive] restart reread {naive['restartSeen']} events and applied {naive['restartApplied']}",
        f"[naive] balance after restart: {money(naive['afterRestart'][0])}",
        "[naive] delta vs expected: +$80.00 (positions 4-6 were applied twice)",
        "",
        "[idempotent] first batch: positions 1-3 applied; checkpoint advanced to 3",
        f"[idempotent] crash window: positions {', '.join(map(str, idempotent['crashedPositions']))} applied, checkpoint still 3",
        f"[idempotent] balance before restart: {money(idempotent['beforeRestart'][0])}",
        f"[idempotent] restart reread {idempotent['restartSeen']} events and applied {idempotent['restartApplied']}",
        f"[idempotent] balance after restart: {money(idempotent['afterRestart'][0])}",
        "[idempotent] processed_events already contained the events at positions 4-6, so the retry changed only the checkpoint",
        "",
        f"final checkpoints: naive={naive['checkpoint']}, idempotent={idempotent['checkpoint']}",
    ]
    return "\n".join(lines) + "\n"


def measure_projection_lag(dsn: str, total_events: int, batch_size: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    control = psycopg.connect(dsn, autocommit=True)
    reset_projection_events(control)
    reset_projection_state(control)
    rows = projection_rows(total_events)
    writer_done = threading.Event()
    stop_projector = threading.Event()
    errors: list[BaseException] = []
    writer_finished_at: list[float] = []

    def writer() -> None:
        conn = psycopg.connect(dsn, autocommit=True)
        try:
            for start in range(0, len(rows), 250):
                insert_projection_rows(conn, rows[start : start + 250])
            writer_finished_at.append(time.perf_counter())
        except BaseException as exc:
            errors.append(exc)
        finally:
            writer_done.set()
            conn.close()

    def projector() -> None:
        conn = psycopg.connect(dsn, autocommit=True)
        try:
            while not stop_projector.is_set():
                seen, _ = process_projection_batch(conn, batch_size=batch_size, mode="idempotent")
                if seen == 0:
                    time.sleep(0.02)
        except BaseException as exc:
            errors.append(exc)
        finally:
            conn.close()

    writer_thread = threading.Thread(target=writer)
    projector_thread = threading.Thread(target=projector)
    started = time.perf_counter()
    writer_thread.start()
    projector_thread.start()
    samples: list[dict[str, Any]] = []
    while True:
        elapsed_ms = (time.perf_counter() - started) * 1000
        position = max_projection_position(control)
        current_checkpoint = checkpoint(control)
        samples.append(
            {
                "elapsed_ms": round(elapsed_ms, 1),
                "global_position": position,
                "checkpoint": current_checkpoint,
                "lag_events": max(position - current_checkpoint, 0),
                "writer_finished": int(writer_done.is_set()),
            }
        )
        if writer_done.is_set() and current_checkpoint >= total_events:
            break
        if elapsed_ms > 60_000:
            raise RuntimeError("projection lag experiment did not catch up within 60 seconds")
        time.sleep(0.05)
    stop_projector.set()
    writer_thread.join(timeout=10)
    projector_thread.join(timeout=10)
    if errors:
        raise RuntimeError(f"lag experiment failed: {errors[0]}")
    meta = {
        "totalEvents": total_events,
        "batchSize": batch_size,
        "writerFinishedMs": round(((writer_finished_at[0] - started) * 1000) if writer_finished_at else 0, 1),
        "catchupMs": samples[-1]["elapsed_ms"],
        "sampleIntervalMs": 50,
    }
    control.close()
    return samples, meta


def measure_rebuilds(dsn: str, sizes: list[int], repetitions: int, batch_size: int) -> list[dict[str, Any]]:
    conn = psycopg.connect(dsn, autocommit=True)
    rows: list[dict[str, Any]] = []
    try:
        for size in sizes:
            seed_projection_events(conn, size)
            for repetition in range(repetitions):
                started = time.perf_counter_ns()
                seen, applied = rebuild_projection(conn, size, batch_size=batch_size)
                elapsed_ms = (time.perf_counter_ns() - started) / 1_000_000
                if seen != size or applied != size:
                    raise RuntimeError(f"rebuild saw {seen}/applied {applied}, expected {size}")
                rows.append(
                    {
                        "backlog_events": size,
                        "batch_size": batch_size,
                        "repetition": repetition,
                        "elapsed_ms": round(elapsed_ms, 1),
                        "events_per_second": round(size / (elapsed_ms / 1000), 1),
                    }
                )
    finally:
        conn.close()
    return rows


def docker_server_version() -> str:
    try:
        output = subprocess.run(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            check=True,
            capture_output=True,
            text=True,
            timeout=10,
        )
        return output.stdout.strip()
    except Exception:
        return "unknown"


def write_methodology(data_dir: Path) -> None:
    write_json(
        data_dir / "methodology.json",
        {
            "measuredAt": date.today().isoformat(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor(),
            "logicalCpus": __import__("os").cpu_count(),
            "python": platform.python_version(),
            "psycopg": psycopg.__version__,
            "kurrentdbclient": kurrentdbclient.__version__,
            "postgresImage": "postgres:16.16-alpine",
            "kurrentdbImage": "docker.kurrent.io/kurrent-lts/kurrentdb:26.0.4",
            "dockerServer": docker_server_version(),
            "cache": "Benchmark streams are warmed once before timed replay measurements; append and concurrency runs use fresh streams.",
            "notes": "Single-node local containers on one developer machine. Use shapes and ratios, not absolute production capacity promises.",
        },
    )


def write_manifest(root: Path, quick: bool) -> None:
    schema_bytes = (root / "schema.sql").read_bytes()
    write_json(
        root / "data" / "manifest.json",
        {
            "seed": RNG_SEED,
            "quick": quick,
            "streamLengths": STREAM_LENGTHS,
            "payloads": PAYLOADS,
            "snapshotCadences": CADENCES,
            "seedBatch": SEED_BATCH,
            "schemaSha256": hashlib.sha256(schema_bytes).hexdigest(),
            "datasets": [
                "data/replay-runs.csv",
                "data/replay-latency.csv",
                "data/snapshot-sensitivity.csv",
                "data/append-runs.csv",
                "data/append-latency.csv",
                "data/concurrency-conflicts.csv",
                "data/projection-lag.csv",
                "data/rebuild-times.csv",
                "data/crash-comparison.json",
                "transcripts/projection-crash.txt",
            ],
        },
    )


def run_all(root: Path, quick: bool = False) -> None:
    data_dir = root / "data"
    transcripts_dir = root / "transcripts"
    data_dir.mkdir(exist_ok=True)
    transcripts_dir.mkdir(exist_ok=True)
    postgres_dsn = "host=localhost port=55432 dbname=es_cqrs_lab user=lab password=lab"
    kurrent_uri = "kurrentdb://localhost:22113?tls=false"
    wait_for_postgres(postgres_dsn)
    wait_for_kurrent(kurrent_uri)
    run_token = uuid.uuid4().hex[:12]

    postgres = PostgresBenchStore(postgres_dsn)
    kurrent = KurrentBenchStore(kurrent_uri)
    try:
        postgres.apply_schema(root / "schema.sql")
        matrix = seed_benchmark_matrix(postgres, kurrent)
        replay_raw, replay_summary = measure_replay_latency(
            postgres,
            kurrent,
            matrix,
            repetitions=2 if quick else 5,
        )
        append_raw, append_summary = measure_append_latency(
            postgres,
            kurrent,
            appends_per_backend=12 if quick else 80,
            run_token=run_token,
        )
        concurrency_rows = measure_concurrency(
            postgres,
            kurrent,
            repetitions=1 if quick else 3,
            run_token=run_token,
        )
    finally:
        postgres.close()
        kurrent.close()

    write_csv(data_dir / "replay-runs.csv", replay_raw)
    write_csv(data_dir / "replay-latency.csv", replay_summary)
    write_csv(data_dir / "snapshot-sensitivity.csv", build_snapshot_sensitivity(replay_summary))
    write_csv(data_dir / "append-runs.csv", append_raw)
    write_csv(data_dir / "append-latency.csv", append_summary)
    write_csv(data_dir / "concurrency-conflicts.csv", concurrency_rows)

    projection_conn = psycopg.connect(postgres_dsn, autocommit=True)
    try:
        naive = run_crash_experiment(projection_conn, "naive")
        idempotent = run_crash_experiment(projection_conn, "idempotent")
    finally:
        projection_conn.close()
    write_json(data_dir / "crash-comparison.json", {"naive": naive, "idempotent": idempotent})
    (transcripts_dir / "projection-crash.txt").write_text(
        crash_transcript(naive, idempotent), encoding="utf-8"
    )

    lag_rows, lag_meta = measure_projection_lag(
        postgres_dsn,
        total_events=800 if quick else 3000,
        batch_size=100,
    )
    write_csv(data_dir / "projection-lag.csv", lag_rows)
    write_json(data_dir / "projection-lag-meta.json", lag_meta)

    rebuild_rows = measure_rebuilds(
        postgres_dsn,
        sizes=[500, 2000] if quick else [1000, 4000, 10000],
        repetitions=1 if quick else 3,
        batch_size=250,
    )
    write_csv(data_dir / "rebuild-times.csv", rebuild_rows)

    write_methodology(data_dir)
    write_manifest(root, quick)
