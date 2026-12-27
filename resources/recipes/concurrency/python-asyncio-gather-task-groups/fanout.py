"""Copy-paste fan-out policies for asyncio: pick the failure semantics first.

Each function implements one policy. They compose with any coroutine — no
network or third-party dependency is required. Python 3.11+.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Coroutine, Mapping
from dataclasses import dataclass
from typing import Any, Generic, Hashable, TypeVar

T = TypeVar("T")
K = TypeVar("K", bound=Hashable)


@dataclass(frozen=True)
class Ok(Generic[T]):
    """One input finished successfully; `value` is its result."""

    value: T


@dataclass(frozen=True)
class Err:
    """One input failed; `error` is the exception it raised."""

    error: BaseException


Outcome = Ok[T] | Err


async def run_all_or_nothing(
    coros: list[Coroutine[Any, Any, T]],
) -> list[T]:
    """Run every coroutine; if one fails, cancel the rest and raise.

    Returns results in input order when all children succeed. On the first
    child failure the group cancels its siblings, waits for their cleanup,
    and raises an ExceptionGroup — catch it with `except*`.
    """

    async with asyncio.TaskGroup() as group:
        tasks = [group.create_task(coro) for coro in coros]
    return [task.result() for task in tasks]


async def run_independent_batch(
    coros: list[Coroutine[Any, Any, T]],
) -> list[Outcome[T]]:
    """Run every coroutine and always wait for all of them.

    Each input gets exactly one slot in the returned list, in input order:
    Ok with the value or Err with the exception. Nothing is cancelled and no
    failure is hidden, because every outcome is reported as a value.
    """
    results = await asyncio.gather(*coros, return_exceptions=True)
    return [
        Err(result) if isinstance(result, BaseException) else Ok(result)
        for result in results
    ]


async def _run_one(
    key: K,
    coro: Coroutine[Any, Any, T],
) -> tuple[K, Outcome[T]]:
    try:
        return key, Ok(await coro)
    except Exception as exc:  # CancelledError must keep propagating.
        return key, Err(exc)


async def run_progressive(
    jobs: Mapping[K, Coroutine[Any, Any, T]],
) -> AsyncIterator[tuple[K, Outcome[T]]]:
    """Yield (key, outcome) pairs in completion order, not input order.

    The key travels inside the runner, so this never relies on comparing the
    objects as_completed yields with your original tasks — a comparison that
    silently fails on Python 3.11/3.12 sync iteration. Consume it fully, or
    wrap it in `contextlib.aclosing()` when you may break out early, so the
    remaining tasks are cancelled and awaited instead of orphaned.
    """
    runners = [
        asyncio.create_task(_run_one(key, coro)) for key, coro in jobs.items()
    ]
    try:
        for wrapper in asyncio.as_completed(runners):
            yield await wrapper
    finally:
        for runner in runners:
            runner.cancel()
        await asyncio.gather(*runners, return_exceptions=True)


async def race_first_success(
    coros: list[Coroutine[Any, Any, T]],
) -> T:
    """Return the first successful result and cancel the losers.

    A fast failure does not end the race: the loop keeps waiting for a
    success. The losers are always cancelled and awaited before returning or
    raising, so no task is orphaned. If every task fails, raises an
    ExceptionGroup with all of the errors.
    """
    tasks = [asyncio.create_task(coro) for coro in coros]
    if not tasks:
        raise ValueError("race_first_success needs at least one coroutine")
    errors: list[Exception] = []
    try:
        for wrapper in asyncio.as_completed(tasks):
            try:
                return await wrapper
            except Exception as exc:
                errors.append(exc)
        raise ExceptionGroup("every task in the race failed", errors)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
