from __future__ import annotations

import asyncio
import gc
import tracemalloc
from typing import Any

from lab_common import OUTPUT_DIR, median, round_row, write_csv, write_json

ITEM_COUNT = 3000
REPETITIONS = 3
WORKER_COUNT = 10
QUEUE_SIZE = 100


async def unit_of_work() -> None:
    await asyncio.sleep(0)


async def measure_gather_shape() -> dict[str, Any]:
    gc.collect()
    tracemalloc.start()
    tracemalloc.reset_peak()
    baseline_current, _ = tracemalloc.get_traced_memory()
    semaphore = asyncio.Semaphore(WORKER_COUNT)
    tasks_created = 0

    async def bounded_unit() -> None:
        async with semaphore:
            await unit_of_work()

    tasks = [asyncio.create_task(bounded_unit()) for _ in range(ITEM_COUNT)]
    tasks_created = len(tasks)
    await asyncio.gather(*tasks)
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {
        "shape": "gather-task-per-item",
        "items": ITEM_COUNT,
        "tasks_created": tasks_created,
        "peak_traced_bytes_delta": peak - baseline_current,
        "end_traced_bytes_delta": current - baseline_current,
    }


async def measure_queue_shape() -> dict[str, Any]:
    gc.collect()
    tracemalloc.start()
    tracemalloc.reset_peak()
    baseline_current, _ = tracemalloc.get_traced_memory()
    queue: asyncio.Queue[int | None] = asyncio.Queue(maxsize=QUEUE_SIZE)

    async def worker() -> None:
        while True:
            item = await queue.get()
            try:
                if item is None:
                    return
                await unit_of_work()
            finally:
                queue.task_done()

    workers = [asyncio.create_task(worker()) for _ in range(WORKER_COUNT)]
    for item in range(ITEM_COUNT):
        await queue.put(item)
    for _ in workers:
        await queue.put(None)
    await queue.join()
    await asyncio.gather(*workers)
    current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {
        "shape": "bounded-queue-worker-pool",
        "items": ITEM_COUNT,
        "tasks_created": len(workers),
        "peak_traced_bytes_delta": peak - baseline_current,
        "end_traced_bytes_delta": current - baseline_current,
    }


async def run_experiment() -> dict[str, Any]:
    rows: list[dict[str, Any]] = []
    for repetition in range(1, REPETITIONS + 1):
        for measure in (measure_gather_shape, measure_queue_shape):
            row = await measure()
            row["repetition"] = repetition
            row["peak_traced_mib_delta"] = row["peak_traced_bytes_delta"] / (1024 * 1024)
            rows.append(round_row(row, 4))
            print(
                f"memory {row['shape']} r{repetition}: "
                f"peak-delta={row['peak_traced_mib_delta']:.2f} MiB tasks={row['tasks_created']}"
            )

    summary = []
    for shape in ("gather-task-per-item", "bounded-queue-worker-pool"):
        items = [row for row in rows if row["shape"] == shape]
        summary.append(
            round_row(
                {
                    "shape": shape,
                    "repetitions": len(items),
                    "items_per_run": ITEM_COUNT,
                    "tasks_created": int(median(row["tasks_created"] for row in items)),
                    "peak_traced_mib_median": median(row["peak_traced_mib_delta"] for row in items),
                    "peak_traced_mib_min": min(row["peak_traced_mib_delta"] for row in items),
                    "peak_traced_mib_max": max(row["peak_traced_mib_delta"] for row in items),
                },
                4,
            )
        )

    write_csv(OUTPUT_DIR / "memory-runs.csv", rows)
    write_json(OUTPUT_DIR / "memory-summary.json", summary)
    return {"runs": rows, "summary": summary}


if __name__ == "__main__":
    asyncio.run(run_experiment())
