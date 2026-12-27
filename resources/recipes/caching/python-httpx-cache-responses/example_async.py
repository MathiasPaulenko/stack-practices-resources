"""Asynchronous httpx cache hit demonstration with a controlled origin."""

import asyncio
import tempfile
from pathlib import Path

import httpx

from cached_client import build_async_cache_client, cache_status


def origin(request: httpx.Request) -> httpx.Response:
    return httpx.Response(
        200,
        json={"products": ["ada", "grace"]},
        headers={"Cache-Control": "max-age=60", "ETag": '"products-v1"'},
    )


async def main() -> None:
    with tempfile.TemporaryDirectory() as directory:
        transport = httpx.MockTransport(origin)
        async with build_async_cache_client(
            Path(directory) / "cache.db",
            next_transport=transport,
        ) as client:
            first = await client.get("https://api.example.test/products")
            second = await client.get("https://api.example.test/products")
            print(f"first={cache_status(first)}")
            print(f"second={cache_status(second)}")


if __name__ == "__main__":
    asyncio.run(main())
