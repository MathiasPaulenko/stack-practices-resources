from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

import aiohttp
from aiolimiter import AsyncLimiter

from controlled_server import ControlledServer


async def fetch_with_semaphore(
    session: aiohttp.ClientSession,
    url: str,
    semaphore: asyncio.Semaphore,
) -> tuple[int, bytes]:
    async with semaphore:
        async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as response:
            return response.status, await response.read()


async def fetch_many_with_connector_limit(urls: list[str], limit: int) -> list[tuple[int, bytes]]:
    connector = aiohttp.TCPConnector(limit=limit)
    async with aiohttp.ClientSession(connector=connector) as session:
        async def fetch(url: str) -> tuple[int, bytes]:
            async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                return response.status, await response.read()

        return await asyncio.gather(*(fetch(url) for url in urls))


async def fetch_many_strictly_paced(urls: list[str], starts_per_second: float) -> list[tuple[int, bytes]]:
    # AsyncLimiter(max_rate=1, time_period=1/rate) avoids the initial burst of
    # AsyncLimiter(rate, 1). It paces starts; it does not cap response concurrency.
    limiter = AsyncLimiter(1, 1 / starts_per_second)
    async with aiohttp.ClientSession() as session:
        async def fetch(url: str) -> tuple[int, bytes]:
            async with limiter:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as response:
                    return response.status, await response.read()

        return await asyncio.gather(*(fetch(url) for url in urls))


async def process_with_bounded_queue(
    items: list[str],
    worker_count: int,
    queue_size: int,
    process_item: Callable[[str], Awaitable[None]],
) -> None:
    queue: asyncio.Queue[str | None] = asyncio.Queue(maxsize=queue_size)

    async def worker() -> None:
        while True:
            item = await queue.get()
            try:
                if item is None:
                    return
                await process_item(item)
            finally:
                queue.task_done()

    workers = [asyncio.create_task(worker()) for _ in range(worker_count)]
    for item in items:
        await queue.put(item)
    for _ in workers:
        await queue.put(None)
    await queue.join()
    await asyncio.gather(*workers)


async def smoke_test() -> None:
    server = ControlledServer(latency_s=0.05, reject_above=3)
    await server.start()
    try:
        async with aiohttp.ClientSession() as session:
            semaphore = asyncio.Semaphore(3)
            results = await asyncio.gather(
                *(fetch_with_semaphore(session, server.url, semaphore) for _ in range(10))
            )
        print(f"smoke test: statuses={sorted(set(status for status, _ in results))} max_in_flight={server.max_in_flight}")
    finally:
        await server.close()


if __name__ == "__main__":
    asyncio.run(smoke_test())
