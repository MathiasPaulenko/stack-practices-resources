from __future__ import annotations

import asyncio
from typing import Any

from lab_common import OUTPUT_DIR, write_json

ACQUIRE_PROBE_TIMEOUT_S = 0.15


async def probe_acquires(semaphore: asyncio.Semaphore) -> bool:
    try:
        async with asyncio.timeout(ACQUIRE_PROBE_TIMEOUT_S):
            await semaphore.acquire()
    except TimeoutError:
        return False
    semaphore.release()
    return True


async def correct_cancellation_case() -> dict[str, Any]:
    semaphore = asyncio.Semaphore(1)

    async def cancelled_inside_permit() -> None:
        async with semaphore:
            await asyncio.sleep(30)

    task = asyncio.create_task(cancelled_inside_permit())
    await asyncio.sleep(0.02)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    return {
        "case": "async-with-cancelled-waiter-or-body",
        "permit_available_after_cancellation": await probe_acquires(semaphore),
    }


async def context_manager_exception_case() -> dict[str, Any]:
    semaphore = asyncio.Semaphore(1)

    async def failing_work() -> None:
        async with semaphore:
            raise RuntimeError("intentional failure")

    try:
        await failing_work()
    except RuntimeError:
        pass
    return {
        "case": "async-with-exception-in-body",
        "permit_available_after_exception": await probe_acquires(semaphore),
    }


async def manual_leak_case() -> dict[str, Any]:
    semaphore = asyncio.Semaphore(1)
    await semaphore.acquire()
    # Intentionally wrong: no try/finally. This is the leak the recipe warns about.
    # The permit is released after measurement so the local process exits cleanly.
    leaked_probe = await probe_acquires(semaphore)
    semaphore.release()
    return {
        "case": "manual-acquire-without-finally",
        "permit_available_without_release": leaked_probe,
        "permit_available_after_manual_cleanup": await probe_acquires(semaphore),
    }


async def bounded_overrelease_case() -> dict[str, Any]:
    semaphore = asyncio.BoundedSemaphore(1)
    await semaphore.acquire()
    semaphore.release()
    try:
        semaphore.release()
    except ValueError as exc:
        error = str(exc)
    else:
        error = ""
    return {
        "case": "bounded-semaphore-double-release",
        "raised_value_error": bool(error),
        "error": error,
    }


async def acquisition_timeout_case() -> dict[str, Any]:
    semaphore = asyncio.Semaphore(1)
    await semaphore.acquire()
    shed = False
    try:
        try:
            async with asyncio.timeout(0.05):
                await semaphore.acquire()
        except TimeoutError:
            shed = True
    finally:
        semaphore.release()
    return {
        "case": "acquisition-timeout-under-saturation",
        "shed_load": shed,
        "permit_available_after_release": await probe_acquires(semaphore),
    }


async def run_experiment() -> dict[str, Any]:
    cases = [
        await correct_cancellation_case(),
        await context_manager_exception_case(),
        await manual_leak_case(),
        await bounded_overrelease_case(),
        await acquisition_timeout_case(),
    ]
    result = {
        "probe_timeout_s": ACQUIRE_PROBE_TIMEOUT_S,
        "cases": cases,
    }
    result["expectations"] = {
        "async-with-cancelled-waiter-or-body": "permit returns",
        "async-with-exception-in-body": "permit returns",
        "manual-acquire-without-finally": "permit does not return until manually released",
        "bounded-semaphore-double-release": "ValueError",
        "acquisition-timeout-under-saturation": "caller sheds load instead of waiting forever",
    }
    write_json(OUTPUT_DIR / "cancellation-summary.json", result)
    print("cancellation permit checks written")
    return result


if __name__ == "__main__":
    asyncio.run(run_experiment())
