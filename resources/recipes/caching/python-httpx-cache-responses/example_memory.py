"""In-memory Hishel storage needs an explicit SQLite connection."""

import sqlite3

import httpx
from hishel import CacheOptions, SqliteStorage
from hishel.httpx import CacheTransport

from cached_client import cache_status


def origin(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, content=b"memory", headers={"Cache-Control": "max-age=60"})


connection = sqlite3.connect(":memory:", check_same_thread=False)
storage = SqliteStorage(connection=connection)
transport = CacheTransport(
    httpx.MockTransport(origin),
    storage=storage,
    rfc=CacheOptions(shared=True),
)
with httpx.Client(transport=transport) as client:
    first = client.get("https://api.example.test/memory")
    second = client.get("https://api.example.test/memory")
    print(f"memory_first={cache_status(first)['from_cache']}")
    print(f"memory_second={cache_status(second)['from_cache']}")
connection.close()
