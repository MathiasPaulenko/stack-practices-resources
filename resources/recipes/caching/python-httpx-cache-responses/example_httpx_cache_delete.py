"""Explicitly delete one httpx-cache entry by its exposed cache key."""

import tempfile
from pathlib import Path

import httpx
import httpx_cache


def origin(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, content=b"item", headers={"Cache-Control": "max-age=60"})


with tempfile.TemporaryDirectory() as directory:
    cache = httpx_cache.SqliteCache(Path(directory) / "cache.db")
    client = httpx_cache.wrap(
        httpx.Client(transport=httpx.MockTransport(origin)),
        cache=cache,
        policy="rfc9111",
        shared=True,
    )
    first = client.get("https://api.example.test/item")
    second = client.get("https://api.example.test/item")
    cache.delete(second.extensions["cache_key"])
    third = client.get("https://api.example.test/item")
    client.close()
    cache.close()
    statuses = [
        first.extensions["from_cache"],
        second.extensions["from_cache"],
        third.extensions["from_cache"],
    ]
    print(f"delete_sequence={statuses}")
