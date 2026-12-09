from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any

import aiohttp
from aiolimiter import AsyncLimiter

from controlled_server import ControlledServer
from http_workload import run_task_per_request
from lab_common import OUTPUT_DIR, RequestEvent, median, monotonic, percentile, round_row, write_csv, write_json

REQUEST_COUNT = 60
REPETITIONS = 3
CONCURRENCY_LIMIT = 10
RATE_PERIOD_S = 0.05  # strict 20 starts/second
LATENCIES_S = [0.05, 0.2]
MECHANISMS = ["semaphore", "rate-limiter"]


async def run_once(mechanism: str, latency_s: float, repetition: int) -> tuple[list[RequestEvent], dict[str, Any]]:
    server = ControlledServer(latency_s=latency_s)
    await server.start()
    events: list[RequestEvent] = []
    session = aiohttp.ClientSession()
    try:
        urls = [server.url for _ in range(REQUEST_COUNT)]
        semaphore = asyncio.Semaphore(CONCURRENCY_LIMIT) if mechanism == "semaphore" else None
        limiter = AsyncLimiter(1, RATE_PERIOD_S) if mechanism == "rate-limiter" else None
        t0 = monotonic()
        await run_task_per_request(
            session,
            urls,
            events,
            scenario="latency",
            mechanism=f"{mechanism}-{int(latency_s * 1000)}ms",
            repetition=repetition,
            t0=t0,
            semaphore=semaphore,
            limiter=limiter,
        )
        duration = monotonic() - t0
    finally:
        await session.close()
        await server.close()

    starts = sorted(event.start_s for event in events)
    start_span = starts[-1] - starts[0] if len(starts) > 1 else 0.0
    acquire_waits = [event.acquire_wait_ms for event in events]
    summary = {
        "mechanism": mechanism,
        "latency_ms": int(latency_s * 1000),
        "repetition": repetition,
        "requests": len(events),
        "duration_s": duration,
        "completion_throughput_rps": len(events) / duration,
        "start_rate_rps": (len(starts) - 1) / start_span if start_span > 0 else 0.0,
        "server_max_in_flight": server.max_in_flight,
        "errors": sum(1 for event in events if event.error),
        "p95_acquire_wait_ms": percentile(acquire_waits, 95),
    }
    return events, summary


def aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[tuple[str, int], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[(row["mechanism"], row["latency_ms"])].append(row)

    output = []
    for (mechanism, latency_ms), items in grouped.items():
        row: dict[str, Any] = {
            "mechanism": mechanism,
            "latency_ms": latency_ms,
            "repetitions": len(items),
            "duration_median_s": median(item["duration_s"] for item in items),
            "completion_throughput_median_rps": median(item["completion_throughput_rps"] for item in items),
            "start_rate_median_rps": median(item["start_rate_rps"] for item in items),
            "start_rate_min_rps": min(item["start_rate_rps"] for item in items),
            "start_rate_max_rps": max(item["start_rate_rps"] for item in items),
            "server_max_in_flight_median": median(item["server_max_in_flight"] for item in items),
            "errors_total": sum(item["errors"] for item in items),
            "p95_acquire_wait_median_ms": median(item["p95_acquire_wait_ms"] for item in items),
        }
        output.append(round_row(row))
    return sorted(output, key=lambda row: (row["mechanism"], row["latency_ms"]))


async def run_experiment() -> dict[str, Any]:
    all_events: list[dict[str, Any]] = []
    runs: list[dict[str, Any]] = []
    for repetition in range(1, REPETITIONS + 1):
        for latency_s in LATENCIES_S:
            for mechanism in MECHANISMS:
                events, summary = await run_once(mechanism, latency_s, repetition)
                all_events.extend(event.as_dict() for event in events)
                runs.append(round_row(summary))
                print(
                    f"latency {mechanism} {summary['latency_ms']}ms r{repetition}: "
                    f"start-rate={summary['start_rate_rps']:.1f}/s max-in-flight={summary['server_max_in_flight']}"
                )

    summary_rows = aggregate(runs)
    write_csv(OUTPUT_DIR / "latency-events.csv", all_events)
    write_csv(OUTPUT_DIR / "latency-runs.csv", runs)
    write_json(OUTPUT_DIR / "latency-summary.json", summary_rows)
    return {"runs": runs, "summary": summary_rows}


if __name__ == "__main__":
    asyncio.run(run_experiment())
