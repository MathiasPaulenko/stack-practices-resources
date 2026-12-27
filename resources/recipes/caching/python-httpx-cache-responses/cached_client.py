"""Verified HTTP response caching clients for httpx applications."""

from pathlib import Path
from typing import Any

import httpx
from hishel import AsyncSqliteStorage, CacheOptions, SqliteStorage
from hishel.httpx import AsyncCacheTransport, CacheTransport

DEFAULT_CACHE_PATH = Path(".cache/httpx-api-cache.db")
DEFAULT_MAX_SIZE = 100 * 1024 * 1024


def cache_status(response: httpx.Response) -> dict[str, Any]:
    """Return Hishel's hit/miss/revalidation flags for a response."""
    return response.extensions.get("caching", {})


def _database_path(cache_path: str | Path) -> str:
    path = Path(cache_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


def build_cache_client(
    cache_path: str | Path = DEFAULT_CACHE_PATH,
    *,
    default_ttl: int | None = 3600,
    default_tti: int | None = None,
    max_size: int | None = DEFAULT_MAX_SIZE,
    max_stream_size: int | None = 10 * 1024 * 1024,
    shared: bool = True,
    next_transport: httpx.BaseTransport | None = None,
    **client_kwargs: Any,
) -> httpx.Client:
    """Build a synchronous httpx client with RFC 9111 response caching."""
    storage = SqliteStorage(
        database_path=_database_path(cache_path),
        default_ttl=default_ttl,
        default_tti=default_tti,
        max_size=max_size,
        max_stream_size=max_stream_size,
    )
    transport = CacheTransport(
        next_transport=next_transport if next_transport is not None else httpx.HTTPTransport(),
        storage=storage,
        rfc=CacheOptions(shared=shared),
    )
    options = {"follow_redirects": True, "timeout": 10.0, **client_kwargs}
    return httpx.Client(transport=transport, **options)


def build_async_cache_client(
    cache_path: str | Path = DEFAULT_CACHE_PATH,
    *,
    default_ttl: int | None = 3600,
    default_tti: int | None = None,
    max_size: int | None = DEFAULT_MAX_SIZE,
    max_stream_size: int | None = 10 * 1024 * 1024,
    shared: bool = True,
    next_transport: httpx.AsyncBaseTransport | None = None,
    **client_kwargs: Any,
) -> httpx.AsyncClient:
    """Build an asynchronous httpx client with RFC 9111 response caching."""
    storage = AsyncSqliteStorage(
        database_path=_database_path(cache_path),
        default_ttl=default_ttl,
        default_tti=default_tti,
        max_size=max_size,
        max_stream_size=max_stream_size,
    )
    transport = AsyncCacheTransport(
        next_transport=next_transport if next_transport is not None else httpx.AsyncHTTPTransport(),
        storage=storage,
        rfc=CacheOptions(shared=shared),
    )
    options = {"follow_redirects": True, "timeout": 10.0, **client_kwargs}
    return httpx.AsyncClient(transport=transport, **options)
