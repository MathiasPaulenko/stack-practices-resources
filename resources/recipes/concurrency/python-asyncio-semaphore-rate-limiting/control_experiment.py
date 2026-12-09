from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any

import aiohttp
from aiolimiter import AsyncLimiter

from controlled_server import ControlledServer
from http_workload import run_bounded_queue, run_task_per_request
from lab_common import OUTPUT_DIR, RequestEvent, median, monotonic, percentile, round_row, write_csv, write_json

REQUEST_COUNT = 60
REPETITIONS = 3
SERVER_LATENCY_S = 0.1
SERVER_REJECT_ABOVE = 10
CONCURRENCY_LIMIT = 10
RATE_PERIOD_S = 0.05  # one start every 50 ms: 20 starts/second, no initial burst


async def run_once(mechanism: str, repetition: int) -> tuple[list[RequestEvent], dict[str, Any]]:
    reject_above = None if mechanism == "unlimited-no-reject" else SERVER_REJECT_ABOVE
    server = ControlledServer(latency_s=SERVER_LATENCY_S, reject_above=reject_above)
    await server.start()
    events: list[RequestEvent] = []
    connector = None
    if mechanism == "connector-limit":
        connector = aiohttp.TCPConnector(limit=CONCURRENCY_LIMIT)
    session = aiohttp.ClientSession(connector=connector) if connector else aiohttp.ClientSession()
    try:
        urls = [server.url for _ in range(REQUEST_COUNT)]
        semaphore = asyncio.Semaphore(CONCURRENCY_LIMIT) if mechanism in {"semaphore", "semaphore+rate-limiter"} else None
        limiter = AsyncLimiter(1, RATE_PERIOD_S) if mechanism in {"rate-limiter", "semaphore+rate-limiter"} else None
        t0 = monotonic()
        if mechanism == "bounded-queue":
            tasks_created = await run_bounded_queue(
                session,
                urls,
                events,
                scenario="control",
                mechanism=mechanism,
                repetition=repetition,
                t0=t0,
                worker_count=CONCURRENCY_LIMIT,
                queue_size=20,
            )
        else:
            tasks_created = await run_task_per_request(
                session,
                urls,
                events,
                scenario="control",
                mechanism=mechanism,
                repetition=repetition,
                t0=t0,
                semaphore=semaphore,
                limiter=limiter,
            )
        duration = monotonic() - t0
    finally:
        await session.close()
        await server.close()

    statuses = [event.status for event in events]
    acquire_waits = [event.acquire_wait_ms for event in events]
    summary = {
        "mechanism": mechanism,
        "repetition": repetition,
        "requests": len(events),
        "duration_s": duration,
        "completion_throughput_rps": len(events) / duration,
        "server_max_in_flight": server.max_in_flight,
        "status_200": statuses.count(200),
        "status_429": statuses.count(429),
        "errors": sum(1 for event in events if event.error),
        "tasks_created": tasks_created,
        "p50_acquire_wait_ms": percentile(acquire_waits, 50),
        "p95_acquire_wait_ms": percentile(acquire_waits, 95),
        "server_rejected_requests": server.rejected_requests,
    }
    return events, summary


def aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["mechanism"]].append(row)

    output = []
    for mechanism, items in grouped.items():
        aggregate_row: dict[str, Any] = {
            "mechanism": mechanism,
            "repetitions": len(items),
            "requests_per_run": int(median(row["requests"] for row in items)),
            "duration_median_s": median(row["duration_s"] for row in items),
            "duration_min_s": min(row["duration_s"] for row in items),
            "duration_max_s": max(row["duration_s"] for row in items),
            "completion_throughput_median_rps": median(row["completion_throughput_rps"] for row in items),
            "server_max_in_flight_median": median(row["server_max_in_flight"] for row in items),
            "server_max_in_flight_max": max(row["server_max_in_flight"] for row in items),
            "status_429_median": median(row["status_429"] for row in items),
            "status_429_range": f"{min(row['status_429'] for row in items)}–{max(row['status_429'] for row in items)}",
            "errors_total": sum(row["errors"] for row in items),
            "tasks_created": int(median(row["tasks_created"] for row in items)),
            "p95_acquire_wait_median_ms": median(row["p95_acquire_wait_ms"] for row in items),
        }
        output.append(round_row(aggregate_row))
    order = ["unlimited-no-reject", "unlimited", "semaphore", "connector-limit", "rate-limiter", "semaphore+rate-limiter", "bounded-queue"]
    return sorted(output, key=lambda row: order.index(row["mechanism"]))


async def run_experiment() -> dict[str, Any]:
    mechanisms = ["unlimited-no-reject", "unlimited", "semaphore", "connector-limit", "rate-limiter", "semaphore+rate-limiter", "bounded-queue"]
    all_events: list[dict[str, Any]] = []
    runs: list[dict[str, Any]] = []
    for repetition in range(1, REPETITIONS + 1):
        for mechanism in mechanisms:
            events, summary = await run_once(mechanism, repetition)
            all_events.extend(event.as_dict() for event in events)
            runs.append(round_row(summary))
            print(
                f"control {mechanism} r{repetition}: "
                f"{summary['duration_s']:.2f}s max-in-flight={summary['server_max_in_flight']} "
                f"429={summary['status_429']}"
            )

    summary_rows = aggregate(runs)
    write_csv(OUTPUT_DIR / "control-events.csv", all_events)
    write_csv(OUTPUT_DIR / "control-runs.csv", runs)
    write_json(OUTPUT_DIR / "control-summary.json", summary_rows)
    return {"runs": runs, "summary": summary_rows}


if __name__ == "__main__":
    asyncio.run(run_experiment())
