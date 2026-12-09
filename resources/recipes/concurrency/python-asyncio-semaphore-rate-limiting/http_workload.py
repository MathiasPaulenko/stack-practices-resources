from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

import aiohttp
from aiolimiter import AsyncLimiter

from lab_common import RequestEvent, monotonic

FetchWorker = Callable[[int, str], Awaitable[None]]


async def timed_get(
    session: aiohttp.ClientSession,
    url: str,
    events: list[RequestEvent],
    *,
    scenario: str,
    mechanism: str,
    repetition: int,
    request_id: int,
    host: str,
    t0: float,
    acquire_wait_s: float = 0.0,
) -> None:
    start = monotonic()
    status = 0
    error = ""
    try:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=5)) as response:
            status = response.status
            await response.read()
    except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
        error = type(exc).__name__
    end = monotonic()
    events.append(
        RequestEvent(
            scenario=scenario,
            mechanism=mechanism,
            repetition=repetition,
            request_id=request_id,
            host=host,
            enqueue_s=0.0,
            acquire_wait_ms=acquire_wait_s * 1000,
            start_s=start - t0,
            end_s=end - t0,
            status=status,
            error=error,
        )
    )


async def call_timed_get(
    session: aiohttp.ClientSession,
    url: str,
    events: list[RequestEvent],
    *,
    scenario: str,
    mechanism: str,
    repetition: int,
    request_id: int,
    host: str,
    t0: float,
    acquire_start: float,
) -> None:
    await timed_get(
        session,
        url,
        events,
        scenario=scenario,
        mechanism=mechanism,
        repetition=repetition,
        request_id=request_id,
        host=host,
        t0=t0,
        acquire_wait_s=monotonic() - acquire_start,
    )


async def run_task_per_request(
    session: aiohttp.ClientSession,
    urls: list[str],
    events: list[RequestEvent],
    *,
    scenario: str,
    mechanism: str,
    repetition: int,
    t0: float,
    host: str = "default",
    semaphore: asyncio.Semaphore | None = None,
    limiter: AsyncLimiter | None = None,
) -> int:
    async def one(index: int, url: str) -> None:
        acquire_start = monotonic()
        if limiter is not None and semaphore is not None:
            # The rate token is taken closest to the network start. That can hold a
            # semaphore permit while pacing, but it avoids consuming quota early.
            async with semaphore:
                async with limiter:
                    await call_timed_get(
                        session,
                        url,
                        events,
                        scenario=scenario,
                        mechanism=mechanism,
                        repetition=repetition,
                        request_id=index,
                        host=host,
                        t0=t0,
                        acquire_start=acquire_start,
                    )
            return
        if limiter is not None:
            async with limiter:
                await call_timed_get(
                    session,
                    url,
                    events,
                    scenario=scenario,
                    mechanism=mechanism,
                    repetition=repetition,
                    request_id=index,
                    host=host,
                    t0=t0,
                    acquire_start=acquire_start,
                )
            return
        if semaphore is not None:
            async with semaphore:
                await call_timed_get(
                    session,
                    url,
                    events,
                    scenario=scenario,
                    mechanism=mechanism,
                    repetition=repetition,
                    request_id=index,
                    host=host,
                    t0=t0,
                    acquire_start=acquire_start,
                )
            return
        await timed_get(
            session,
            url,
            events,
            scenario=scenario,
            mechanism=mechanism,
            repetition=repetition,
            request_id=index,
            host=host,
            t0=t0,
        )

    await asyncio.gather(*(one(index, url) for index, url in enumerate(urls)))
    return len(urls)


async def run_bounded_queue(
    session: aiohttp.ClientSession,
    urls: list[str],
    events: list[RequestEvent],
    *,
    scenario: str,
    mechanism: str,
    repetition: int,
    t0: float,
    worker_count: int,
    queue_size: int,
    host: str = "default",
) -> int:
    queue: asyncio.Queue[tuple[int, str] | None] = asyncio.Queue(maxsize=queue_size)

    async def worker() -> None:
        while True:
            item = await queue.get()
            try:
                if item is None:
                    return
                index, url = item
                await timed_get(
                    session,
                    url,
                    events,
                    scenario=scenario,
                    mechanism=mechanism,
                    repetition=repetition,
                    request_id=index,
                    host=host,
                    t0=t0,
                )
            finally:
                queue.task_done()

    workers = [asyncio.create_task(worker()) for _ in range(worker_count)]
    for index, url in enumerate(urls):
        await queue.put((index, url))
    for _ in workers:
        await queue.put(None)
    await queue.join()
    await asyncio.gather(*workers)
    return worker_count
