from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any

import aiohttp

from controlled_server import ControlledServer
from http_workload import timed_get
from lab_common import OUTPUT_DIR, RequestEvent, median, monotonic, round_row, write_csv, write_json

REQUESTS_PER_HOST = 20
REPETITIONS = 3
FAST_LATENCY_S = 0.05
SLOW_LATENCY_S = 0.3
TOTAL_PERMITS = 10
PER_HOST_PERMITS = 5


async def one_limited(
    session: aiohttp.ClientSession,
    url: str,
    events: list[RequestEvent],
    *,
    mechanism: str,
    repetition: int,
    request_id: int,
    host: str,
    t0: float,
    semaphore: asyncio.Semaphore | None,
) -> None:
    acquire_start = monotonic()
    if semaphore is None:
        await timed_get(
            session,
            url,
            events,
            scenario="per-host",
            mechanism=mechanism,
            repetition=repetition,
            request_id=request_id,
            host=host,
            t0=t0,
        )
        return
    async with semaphore:
        await timed_get(
            session,
            url,
            events,
            scenario="per-host",
            mechanism=mechanism,
            repetition=repetition,
            request_id=request_id,
            host=host,
            t0=t0,
            acquire_wait_s=monotonic() - acquire_start,
        )


async def run_once(mechanism: str, repetition: int) -> tuple[list[RequestEvent], dict[str, Any]]:
    fast_server = ControlledServer(latency_s=FAST_LATENCY_S)
    slow_server = ControlledServer(latency_s=SLOW_LATENCY_S)
    await fast_server.start()
    await slow_server.start()
    events: list[RequestEvent] = []
    connector = aiohttp.TCPConnector(limit_per_host=PER_HOST_PERMITS) if mechanism == "connector-per-host" else None
    session = aiohttp.ClientSession(connector=connector) if connector else aiohttp.ClientSession()
    try:
        shared_semaphore = asyncio.Semaphore(TOTAL_PERMITS)
        per_host_semaphores = {
            "fast": asyncio.Semaphore(PER_HOST_PERMITS),
            "slow": asyncio.Semaphore(PER_HOST_PERMITS),
        }
        workload: list[tuple[int, str, str]] = []
        # Slow work is submitted first on purpose: it reproduces the noisy-neighbor case.
        for index in range(REQUESTS_PER_HOST):
            workload.append((index, slow_server.url, "slow"))
        for index in range(REQUESTS_PER_HOST, REQUESTS_PER_HOST * 2):
            workload.append((index, fast_server.url, "fast"))

        t0 = monotonic()
        tasks = []
        for index, url, host in workload:
            if mechanism == "shared-semaphore":
                semaphore = shared_semaphore
            elif mechanism == "per-host-semaphores":
                semaphore = per_host_semaphores[host]
            else:
                semaphore = None
            tasks.append(
                one_limited(
                    session,
                    url,
                    events,
                    mechanism=mechanism,
                    repetition=repetition,
                    request_id=index,
                    host=host,
                    t0=t0,
                    semaphore=semaphore,
                )
            )
        await asyncio.gather(*tasks)
        duration = monotonic() - t0
    finally:
        await session.close()
        await fast_server.close()
        await slow_server.close()

    fast_events = [event for event in events if event.host == "fast"]
    slow_events = [event for event in events if event.host == "slow"]
    summary = {
        "mechanism": mechanism,
        "repetition": repetition,
        "requests": len(events),
        "duration_s": duration,
        "fast_finish_s": max(event.end_s for event in fast_events),
        "slow_finish_s": max(event.end_s for event in slow_events),
        "fast_server_max_in_flight": fast_server.max_in_flight,
        "slow_server_max_in_flight": slow_server.max_in_flight,
        "errors": sum(1 for event in events if event.error),
        "fast_mean_acquire_wait_ms": sum(event.acquire_wait_ms for event in fast_events) / len(fast_events),
        "slow_mean_acquire_wait_ms": sum(event.acquire_wait_ms for event in slow_events) / len(slow_events),
    }
    return events, summary


def aggregate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[row["mechanism"]].append(row)

    output = []
    for mechanism, items in grouped.items():
        row: dict[str, Any] = {
            "mechanism": mechanism,
            "repetitions": len(items),
            "duration_median_s": median(item["duration_s"] for item in items),
            "fast_finish_median_s": median(item["fast_finish_s"] for item in items),
            "fast_finish_min_s": min(item["fast_finish_s"] for item in items),
            "fast_finish_max_s": max(item["fast_finish_s"] for item in items),
            "slow_finish_median_s": median(item["slow_finish_s"] for item in items),
            "fast_server_max_in_flight_median": median(item["fast_server_max_in_flight"] for item in items),
            "slow_server_max_in_flight_median": median(item["slow_server_max_in_flight"] for item in items),
            "errors_total": sum(item["errors"] for item in items),
            "fast_mean_acquire_wait_median_ms": median(item["fast_mean_acquire_wait_ms"] for item in items),
        }
        output.append(round_row(row))
    order = ["shared-semaphore", "per-host-semaphores", "connector-per-host"]
    return sorted(output, key=lambda row: order.index(row["mechanism"]))


async def run_experiment() -> dict[str, Any]:
    mechanisms = ["shared-semaphore", "per-host-semaphores", "connector-per-host"]
    all_events: list[dict[str, Any]] = []
    runs: list[dict[str, Any]] = []
    for repetition in range(1, REPETITIONS + 1):
        for mechanism in mechanisms:
            events, summary = await run_once(mechanism, repetition)
            all_events.extend(event.as_dict() for event in events)
            runs.append(round_row(summary))
            print(
                f"per-host {mechanism} r{repetition}: "
                f"fast-finish={summary['fast_finish_s']:.2f}s slow-finish={summary['slow_finish_s']:.2f}s"
            )

    summary_rows = aggregate(runs)
    write_csv(OUTPUT_DIR / "per-host-events.csv", all_events)
    write_csv(OUTPUT_DIR / "per-host-runs.csv", runs)
    write_json(OUTPUT_DIR / "per-host-summary.json", summary_rows)
    return {"runs": runs, "summary": summary_rows}


if __name__ == "__main__":
    asyncio.run(run_experiment())
