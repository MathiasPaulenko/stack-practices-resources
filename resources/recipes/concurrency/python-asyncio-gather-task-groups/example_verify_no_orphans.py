"""Verify a fan-out policy leaves no orphan tasks behind."""

import asyncio

from fanout import race_first_success, run_independent_batch


async def job(i: int, delay: float, fail: bool = False) -> int:
    await asyncio.sleep(delay)
    if fail:
        raise ValueError(f"job {i} failed")
    return i


async def main() -> None:
    await run_independent_batch([job(1, 0.02), job(2, 0.01, fail=True)])
    try:
        await race_first_success([job(1, 0.01), job(2, 5.0)])
    except* ValueError:
        pass

    current = asyncio.current_task()
    orphans = [
        task
        for task in asyncio.all_tasks()
        if task is not current and not task.done()
    ]
    print(f"orphan tasks after both policies: {len(orphans)}")


if __name__ == "__main__":
    asyncio.run(main())
