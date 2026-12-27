from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path

import httpx
import pytest
from cachecontrol import CacheControlAdapter

from cached_client import build_async_cache_client, build_cache_client, cache_status

ROOT = Path(__file__).resolve().parents[1]


def fresh_origin(calls: list[httpx.Request]):
    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            json={"ok": True},
            headers={"Cache-Control": "max-age=60", "ETag": '"fresh-v1"'},
        )

    return handler


def test_fresh_response_is_served_from_sqlite_cache(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []
    transport = httpx.MockTransport(fresh_origin(calls))
    with build_cache_client(tmp_path / "cache.db", next_transport=transport) as client:
        first = client.get("https://api.example.test/products")
        second = client.get("https://api.example.test/products")

    assert cache_status(first) == {"from_cache": False, "revalidated": False, "stored": True}
    assert cache_status(second) == {"from_cache": True, "revalidated": False, "stored": False}
    assert len(calls) == 1


def test_stale_etag_revalidates_and_reuses_the_body(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []
    conditional_headers: list[str | None] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        conditional_headers.append(request.headers.get("if-none-match"))
        if request.headers.get("if-none-match") == '"etag-v1"':
            return httpx.Response(
                304,
                headers={"Cache-Control": "max-age=0", "ETag": '"etag-v1"'},
            )
        return httpx.Response(
            200,
            content=b"cached body",
            headers={"Cache-Control": "max-age=0", "ETag": '"etag-v1"'},
        )

    transport = httpx.MockTransport(handler)
    with build_cache_client(tmp_path / "cache.db", next_transport=transport) as client:
        first = client.get("https://api.example.test/etag")
        second = client.get("https://api.example.test/etag")

    assert first.text == "cached body"
    assert second.text == "cached body"
    assert cache_status(second) == {"from_cache": True, "revalidated": True, "stored": False}
    assert conditional_headers[1] == '"etag-v1"'


def test_no_store_is_never_reused(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            content=b"sensitive",
            headers={"Cache-Control": "no-store, max-age=60"},
        )

    transport = httpx.MockTransport(handler)
    with build_cache_client(tmp_path / "cache.db", next_transport=transport) as client:
        first = client.get("https://api.example.test/sensitive")
        second = client.get("https://api.example.test/sensitive")

    assert cache_status(first)["stored"] is False
    assert cache_status(second)["from_cache"] is False
    assert len(calls) == 2


def test_shared_cache_does_not_store_private_authorized_response(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            content=b"user secret",
            headers={"Cache-Control": "private, max-age=60"},
        )

    transport = httpx.MockTransport(handler)
    with build_cache_client(tmp_path / "cache.db", next_transport=transport, shared=True) as client:
        headers = {"Authorization": "Bearer token"}
        first = client.get("https://api.example.test/me", headers=headers)
        second = client.get("https://api.example.test/me", headers=headers)

    assert cache_status(first)["stored"] is False
    assert cache_status(second)["from_cache"] is False
    assert len(calls) == 2


def test_post_invalidates_the_cached_get_entry(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.method == "POST":
            return httpx.Response(200, content=b"mutated")
        return httpx.Response(200, content=b"item", headers={"Cache-Control": "max-age=60"})

    transport = httpx.MockTransport(handler)
    with build_cache_client(tmp_path / "cache.db", next_transport=transport) as client:
        client.get("https://api.example.test/item")
        cached = client.get("https://api.example.test/item")
        client.post("https://api.example.test/item")
        after_post = client.get("https://api.example.test/item")

    assert cache_status(cached)["from_cache"] is True
    assert cache_status(after_post)["from_cache"] is False
    assert len([request for request in calls if request.method == "GET"]) == 2


def test_stream_closed_early_is_not_stored(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)

        def stream():
            yield b"aaaa"
            yield b"bbbb"

        return httpx.Response(
            200,
            content=stream(),
            headers={"Cache-Control": "max-age=60"},
        )

    transport = httpx.MockTransport(handler)
    with build_cache_client(tmp_path / "cache.db", next_transport=transport) as client:
        with client.stream("GET", "https://api.example.test/stream") as response:
            assert next(response.iter_bytes()) == b"aaaa"
        with client.stream("GET", "https://api.example.test/stream") as response:
            assert b"".join(response.iter_bytes()) == b"aaaabbbb"
            second_status = cache_status(response)
        with client.stream("GET", "https://api.example.test/stream") as response:
            assert b"".join(response.iter_bytes()) == b"aaaabbbb"
            third_status = cache_status(response)

    assert second_status["from_cache"] is False
    assert third_status["from_cache"] is True
    assert len(calls) == 2


def test_zero_second_per_request_ttl_is_not_reused(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, content=b"ttl", headers={"Cache-Control": "max-age=3600"})

    transport = httpx.MockTransport(handler)
    with build_cache_client(tmp_path / "cache.db", next_transport=transport) as client:
        override = client.get(
            "https://api.example.test/ttl",
            extensions={"caching": {"ttl": 0}},
        )
        normal = client.get("https://api.example.test/ttl")

    assert cache_status(override)["from_cache"] is False
    assert cache_status(normal)["from_cache"] is False
    assert len(calls) == 2


def test_async_client_caches_fresh_response(tmp_path: Path) -> None:
    async def run() -> tuple[dict[str, bool], dict[str, bool], int]:
        calls: list[httpx.Request] = []
        transport = httpx.MockTransport(fresh_origin(calls))
        async with build_async_cache_client(
            tmp_path / "async-cache.db",
            next_transport=transport,
        ) as client:
            first = await client.get("https://api.example.test/products")
            second = await client.get("https://api.example.test/products")
        return cache_status(first), cache_status(second), len(calls)

    first, second, call_count = asyncio.run(run())
    assert first["from_cache"] is False
    assert second["from_cache"] is True
    assert call_count == 1


def test_response_without_freshness_headers_is_not_reused(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, content=b"no freshness")

    transport = httpx.MockTransport(handler)
    with build_cache_client(tmp_path / "cache.db", next_transport=transport) as client:
        first = client.get("https://api.example.test/no-headers")
        second = client.get("https://api.example.test/no-headers")

    assert cache_status(first)["from_cache"] is False
    assert cache_status(second)["from_cache"] is False
    assert len(calls) == 2


def test_sqlite_cache_survives_client_restart(tmp_path: Path) -> None:
    database = tmp_path / "cache.db"
    first_calls: list[httpx.Request] = []
    second_calls: list[httpx.Request] = []

    def first_handler(request: httpx.Request) -> httpx.Response:
        first_calls.append(request)
        return httpx.Response(200, content=b"persisted", headers={"Cache-Control": "max-age=60"})

    def second_handler(request: httpx.Request) -> httpx.Response:
        second_calls.append(request)
        return httpx.Response(200, content=b"persisted", headers={"Cache-Control": "max-age=60"})

    with build_cache_client(database, next_transport=httpx.MockTransport(first_handler)) as client:
        first = client.get("https://api.example.test/persisted")
    with build_cache_client(database, next_transport=httpx.MockTransport(second_handler)) as client:
        second = client.get("https://api.example.test/persisted")

    assert cache_status(first)["from_cache"] is False
    assert cache_status(second)["from_cache"] is True
    assert len(first_calls) == 1
    assert len(second_calls) == 0


def test_redirect_chain_is_reused_without_new_origin_requests(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if request.url.path == "/redirect":
            return httpx.Response(
                301,
                headers={"Location": "/target", "Cache-Control": "max-age=60"},
            )
        return httpx.Response(200, content=b"target", headers={"Cache-Control": "max-age=60"})

    transport = httpx.MockTransport(handler)
    with build_cache_client(tmp_path / "cache.db", next_transport=transport) as client:
        first = client.get("https://api.example.test/redirect")
        second = client.get("https://api.example.test/redirect")

    assert first.status_code == 200
    assert len(second.history) == 1
    assert cache_status(second)["from_cache"] is True
    assert [request.url.path for request in calls] == ["/redirect", "/target"]


def test_zero_max_size_prevents_reuse(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, content=b"bounded", headers={"Cache-Control": "max-age=60"})

    transport = httpx.MockTransport(handler)
    with build_cache_client(
        tmp_path / "cache.db",
        next_transport=transport,
        max_size=0,
    ) as client:
        first = client.get("https://api.example.test/bounded")
        second = client.get("https://api.example.test/bounded")

    assert cache_status(first)["from_cache"] is False
    assert cache_status(second)["from_cache"] is False
    assert len(calls) == 2


def test_cachecontrol_adapter_is_not_an_httpx_transport() -> None:
    adapter = CacheControlAdapter()
    assert not hasattr(adapter, "handle_request")
    assert not hasattr(adapter, "handle_async_request")
    with pytest.raises(TypeError, match="cache_dir"):
        CacheControlAdapter(cache_dir="/tmp/http_cache")
    with pytest.raises(TypeError, match="mount"):
        httpx.Client(mount={"https://": adapter})


def test_sync_example_output_is_exact() -> None:
    result = subprocess.run(
        [sys.executable, "example_sync.py"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout == (
        "first={'from_cache': False, 'revalidated': False, 'stored': True}\n"
        "second={'from_cache': True, 'revalidated': False, 'stored': False}\n"
    )


def test_async_example_output_is_exact() -> None:
    result = subprocess.run(
        [sys.executable, "example_async.py"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout == (
        "first={'from_cache': False, 'revalidated': False, 'stored': True}\n"
        "second={'from_cache': True, 'revalidated': False, 'stored': False}\n"
    )


def test_replay_example_output_is_exact() -> None:
    result = subprocess.run(
        [sys.executable, "example_replay.py"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout == (
        'recorded={"rate":"1.0"} from_cache=False\n'
        'replayed={"rate":"1.0"} from_cache=True\n'
    )


def test_overrides_example_output_is_exact() -> None:
    result = subprocess.run(
        [sys.executable, "example_overrides.py"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout == (
        "ttl_override first=False next=False\n"
        "tenant_keys=[False, False, True]\n"
    )


def test_memory_example_output_is_exact() -> None:
    result = subprocess.run(
        [sys.executable, "example_memory.py"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout == "memory_first=False" + chr(10) + "memory_second=True" + chr(10)


def test_httpx_cache_delete_example_output_is_exact() -> None:
    result = subprocess.run(
        [sys.executable, "example_httpx_cache_delete.py"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    assert result.stdout == "delete_sequence=[False, True, False]" + chr(10)


def test_canonical_matrix_records_the_decisive_difference() -> None:
    matrix_path = ROOT / "outputs" / "cache-matrix.json"
    data = json.loads(matrix_path.read_text(encoding="utf-8"))
    assert data["matrix"]["hishel"]["unsafe_invalidation"] == {
        "get_after_post_from_cache": False,
        "origin_get_requests": 2,
    }
    assert data["matrix"]["httpx-cache"]["unsafe_invalidation"] == {
        "get_after_post_from_cache": True,
        "origin_get_requests": 1,
    }
    assert data["hishel_default_mode_probe"] == {
        "no_store": {"second_from_cache": True, "origin_requests": 1},
        "auth_private": {"second_from_cache": True, "origin_requests": 1},
        "vary": {
            "bodies": ["en", "en", "en"],
            "second_from_cache": True,
            "origin_requests": 1,
        },
    }


def test_body_over_stream_cap_is_not_reused(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(
            200,
            content=b"x" * 100,
            headers={"Cache-Control": "max-age=60"},
        )

    transport = httpx.MockTransport(handler)
    with build_cache_client(
        tmp_path / "cache.db",
        next_transport=transport,
        max_stream_size=10,
    ) as client:
        first = client.get("https://api.example.test/large")
        second = client.get("https://api.example.test/large")

    assert cache_status(first)["stored"] is True
    assert cache_status(second)["from_cache"] is False
    assert len(calls) == 2


def test_zero_idle_tti_is_not_reused(tmp_path: Path) -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, content=b"tti", headers={"Cache-Control": "max-age=60"})

    transport = httpx.MockTransport(handler)
    with build_cache_client(
        tmp_path / "cache.db",
        next_transport=transport,
        default_tti=0,
    ) as client:
        first = client.get("https://api.example.test/tti")
        second = client.get("https://api.example.test/tti")

    assert cache_status(first)["from_cache"] is False
    assert cache_status(second)["from_cache"] is False
    assert len(calls) == 2


def test_sqlite_storage_failure_fails_open_to_origin() -> None:
    calls: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(200, content=b"origin", headers={"Cache-Control": "max-age=60"})

    transport = httpx.MockTransport(handler)
    with build_cache_client(":memory:", next_transport=transport) as client:
        first = client.get("https://api.example.test/fail-open")
        second = client.get("https://api.example.test/fail-open")

    assert first.status_code == 200
    assert second.status_code == 200
    assert cache_status(second)["from_cache"] is False
    assert len(calls) == 2
