"""Measured comparison of httpx response caching libraries."""

from __future__ import annotations

import asyncio
import json
import platform
import tempfile
from datetime import date
from importlib.metadata import version
from pathlib import Path
from typing import Any, Callable

import httpx
import httpx_cache
from cachecontrol import CacheControlAdapter
from hishel import AsyncSqliteStorage, CacheOptions, SqliteStorage
from hishel.httpx import AsyncCacheTransport, CacheTransport

ROOT = Path(__file__).resolve().parent
OUTPUTS = ROOT / "outputs"
BODY = "x" * 8192
BASE_URL = "http://cache-lab.test"
LIBRARIES = ("hishel", "httpx-cache")


class ControlledOrigin:
    """A deterministic httpx MockTransport origin that records every request."""

    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    def handler(self, request: httpx.Request) -> httpx.Response:
        event: dict[str, Any] = {
            "sequence": len(self.events) + 1,
            "method": request.method,
            "path": request.url.path,
            "cache_control": request.headers.get("cache-control"),
            "if_none_match": request.headers.get("if-none-match"),
            "if_modified_since": request.headers.get("if-modified-since"),
            "accept_language": request.headers.get("accept-language"),
            "x_tenant": request.headers.get("x-tenant"),
            "has_authorization": "authorization" in request.headers,
        }
        response, body_bytes = self._route(request)
        event["origin_body_bytes"] = body_bytes
        self.events.append(event)
        return response

    def _route(self, request: httpx.Request) -> tuple[httpx.Response, int]:
        path = request.url.path
        if path == "/fresh":
            return (
                httpx.Response(
                    200,
                    content=BODY,
                    headers={"Cache-Control": "max-age=60", "ETag": '"fresh-v1"'},
                ),
                len(BODY),
            )
        if path == "/etag":
            if request.headers.get("if-none-match") == '"etag-v1"':
                return (
                    httpx.Response(
                        304,
                        headers={"Cache-Control": "max-age=0", "ETag": '"etag-v1"'},
                    ),
                    0,
                )
            return (
                httpx.Response(
                    200,
                    content=BODY,
                    headers={"Cache-Control": "max-age=0", "ETag": '"etag-v1"'},
                ),
                len(BODY),
            )
        if path == "/last-modified":
            validator = "Wed, 01 Jan 2025 00:00:00 GMT"
            headers = {"Cache-Control": "max-age=0", "Last-Modified": validator}
            if request.headers.get("if-modified-since") == validator:
                return httpx.Response(304, headers=headers), 0
            return httpx.Response(200, content=BODY, headers=headers), len(BODY)
        if path == "/no-store":
            body = b"do not store"
            return (
                httpx.Response(
                    200,
                    content=body,
                    headers={"Cache-Control": "no-store, max-age=60"},
                ),
                len(body),
            )
        if path == "/vary":
            language = request.headers.get("accept-language", "none")
            body = language.encode()
            return (
                httpx.Response(
                    200,
                    content=body,
                    headers={"Cache-Control": "max-age=60", "Vary": "Accept-Language"},
                ),
                len(body),
            )
        if path == "/auth-private":
            body = b"user secret"
            return (
                httpx.Response(
                    200,
                    content=body,
                    headers={"Cache-Control": "private, max-age=60"},
                ),
                len(body),
            )
        if path == "/no-validator":
            body = b"fresh body"
            return (
                httpx.Response(200, content=body, headers={"Cache-Control": "max-age=60"}),
                len(body),
            )
        if path == "/redirect":
            return (
                httpx.Response(
                    301,
                    headers={"Location": "/target", "Cache-Control": "max-age=60"},
                ),
                0,
            )
        if path == "/target":
            body = b"redirect target"
            return (
                httpx.Response(200, content=body, headers={"Cache-Control": "max-age=60"}),
                len(body),
            )
        if path == "/item":
            if request.method == "POST":
                body = b"mutated"
                return httpx.Response(200, content=body), len(body)
            body = b"item"
            return (
                httpx.Response(200, content=body, headers={"Cache-Control": "max-age=60"}),
                len(body),
            )
        if path == "/tenant":
            tenant = request.headers.get("x-tenant", "none")
            body = tenant.encode()
            return (
                httpx.Response(
                    200,
                    content=body,
                    headers={"Cache-Control": "public, max-age=60"},
                ),
                len(body),
            )
        if path == "/no-headers":
            body = b"no headers"
            return httpx.Response(200, content=body), len(body)
        if path == "/ttl":
            body = b"ttl body"
            return (
                httpx.Response(200, content=body, headers={"Cache-Control": "max-age=3600"}),
                len(body),
            )
        if path == "/stream":
            chunks = [b"aaaa", b"bbbb"]

            def stream() -> Any:
                yield from chunks

            return (
                httpx.Response(
                    200,
                    content=stream(),
                    headers={"Cache-Control": "max-age=60"},
                ),
                sum(len(chunk) for chunk in chunks),
            )
        return httpx.Response(404, content=b"not found"), len(b"not found")


def _hishel_client(origin: ControlledOrigin, directory: Path) -> httpx.Client:
    storage = SqliteStorage(database_path=str(directory / "hishel.db"))
    transport = CacheTransport(
        next_transport=httpx.MockTransport(origin.handler),
        storage=storage,
        rfc=CacheOptions(shared=True),
    )
    return httpx.Client(transport=transport, follow_redirects=True)


def _httpx_cache_client(
    origin: ControlledOrigin,
    directory: Path,
    *,
    tenant_keys: bool = False,
) -> tuple[httpx.Client, httpx_cache.SqliteCache]:
    cache = httpx_cache.SqliteCache(directory / "httpx-cache.db")
    key_fn = httpx_cache.make_key_fn(include_headers=("x-tenant",)) if tenant_keys else None
    client = httpx_cache.wrap(
        httpx.Client(
            transport=httpx.MockTransport(origin.handler),
            follow_redirects=True,
        ),
        cache=cache,
        policy="rfc9111",
        shared=True,
        key_fn=key_fn,
    )
    return client, cache


def _cache_status(response: httpx.Response, library: str) -> dict[str, Any]:
    if library == "hishel":
        status = response.extensions.get("caching", {})
        return {
            "from_cache": status.get("from_cache"),
            "revalidated": status.get("revalidated"),
            "stored": status.get("stored"),
            "cache_key": None,
        }
    return {
        "from_cache": response.extensions.get("from_cache"),
        "revalidated": response.extensions.get("revalidated"),
        "stored": None,
        "cache_key": response.extensions.get("cache_key"),
    }


def _snapshot(response: httpx.Response, library: str) -> dict[str, Any]:
    body = response.content
    return {
        "method": response.request.method,
        "path": response.request.url.path,
        "status_code": response.status_code,
        "body_bytes": len(body),
        "body_text": body.decode("utf-8", errors="replace") if len(body) <= 120 else f"{len(body)} bytes",
        "history": len(response.history),
        **_cache_status(response, library),
    }


def _run_fresh_hit(client: httpx.Client, library: str) -> list[dict[str, Any]]:
    return [
        _snapshot(client.get(f"{BASE_URL}/fresh"), library),
        _snapshot(client.get(f"{BASE_URL}/fresh"), library),
    ]


def _run_etag_revalidation(client: httpx.Client, library: str) -> list[dict[str, Any]]:
    return [
        _snapshot(client.get(f"{BASE_URL}/etag"), library),
        _snapshot(client.get(f"{BASE_URL}/etag"), library),
    ]


def _run_last_modified(client: httpx.Client, library: str) -> list[dict[str, Any]]:
    return [
        _snapshot(client.get(f"{BASE_URL}/last-modified"), library),
        _snapshot(client.get(f"{BASE_URL}/last-modified"), library),
    ]


def _run_no_headers(client: httpx.Client, library: str) -> list[dict[str, Any]]:
    return [
        _snapshot(client.get(f"{BASE_URL}/no-headers"), library),
        _snapshot(client.get(f"{BASE_URL}/no-headers"), library),
    ]


def _run_no_store(client: httpx.Client, library: str) -> list[dict[str, Any]]:
    return [
        _snapshot(client.get(f"{BASE_URL}/no-store"), library),
        _snapshot(client.get(f"{BASE_URL}/no-store"), library),
    ]


def _run_vary(client: httpx.Client, library: str) -> list[dict[str, Any]]:
    return [
        _snapshot(
            client.get(f"{BASE_URL}/vary", headers={"Accept-Language": language}),
            library,
        )
        for language in ("en", "es", "en")
    ]


def _run_auth_private(client: httpx.Client, library: str) -> list[dict[str, Any]]:
    return [
        _snapshot(
            client.get(f"{BASE_URL}/auth-private", headers={"Authorization": "Bearer token"}),
            library,
        )
        for _ in range(2)
    ]


def _run_no_cache_refresh(client: httpx.Client, library: str) -> list[dict[str, Any]]:
    return [
        _snapshot(client.get(f"{BASE_URL}/no-validator"), library),
        _snapshot(
            client.get(f"{BASE_URL}/no-validator", headers={"Cache-Control": "no-cache"}),
            library,
        ),
        _snapshot(client.get(f"{BASE_URL}/no-validator"), library),
    ]


def _run_redirect_chain(client: httpx.Client, library: str) -> list[dict[str, Any]]:
    return [
        _snapshot(client.get(f"{BASE_URL}/redirect"), library),
        _snapshot(client.get(f"{BASE_URL}/redirect"), library),
    ]


def _run_unsafe_invalidation(client: httpx.Client, library: str) -> list[dict[str, Any]]:
    return [
        _snapshot(client.get(f"{BASE_URL}/item"), library),
        _snapshot(client.get(f"{BASE_URL}/item"), library),
        _snapshot(client.post(f"{BASE_URL}/item"), library),
        _snapshot(client.get(f"{BASE_URL}/item"), library),
    ]


def _run_stream_early_close(client: httpx.Client, library: str) -> list[dict[str, Any]]:
    steps: list[dict[str, Any]] = []
    with client.stream("GET", f"{BASE_URL}/stream") as response:
        first_chunk = next(response.iter_bytes())
        steps.append(
            {
                "step": "close-after-first-chunk",
                "first_chunk": first_chunk.decode(),
                "completed": False,
                **_cache_status(response, library),
            }
        )
    for label in ("second-full-read", "third-full-read"):
        with client.stream("GET", f"{BASE_URL}/stream") as response:
            body = b"".join(response.iter_bytes())
            steps.append(
                {
                    "step": label,
                    "body_text": body.decode(),
                    "body_bytes": len(body),
                    "completed": True,
                    **_cache_status(response, library),
                }
            )
    return steps


def _run_ttl_zero(client: httpx.Client, library: str) -> list[dict[str, Any]]:
    extension = {"caching": {"ttl": 0}} if library == "hishel" else {"cache": {"ttl": 0}}
    return [
        _snapshot(client.get(f"{BASE_URL}/ttl", extensions=extension), library),
        _snapshot(client.get(f"{BASE_URL}/ttl"), library),
    ]


def _run_custom_key(client: httpx.Client, library: str) -> list[dict[str, Any]]:
    steps = []
    for tenant in ("tenant-a", "tenant-b", "tenant-a"):
        extensions = {"caching": {"key": f"{tenant}:tenant"}} if library == "hishel" else None
        steps.append(
            _snapshot(
                client.get(
                    f"{BASE_URL}/tenant",
                    headers={"X-Tenant": tenant},
                    extensions=extensions,
                ),
                library,
            )
        )
    return steps


CASES: dict[str, Callable[[httpx.Client, str], list[dict[str, Any]]]] = {
    "fresh-hit": _run_fresh_hit,
    "etag-revalidation": _run_etag_revalidation,
    "last-modified": _run_last_modified,
    "no-headers": _run_no_headers,
    "no-store": _run_no_store,
    "vary": _run_vary,
    "auth-private": _run_auth_private,
    "no-cache-refresh": _run_no_cache_refresh,
    "redirect-chain": _run_redirect_chain,
    "unsafe-invalidation": _run_unsafe_invalidation,
    "stream-early-close": _run_stream_early_close,
    "ttl-zero": _run_ttl_zero,
    "custom-key": _run_custom_key,
}


def run_case(library: str, case_name: str) -> dict[str, Any]:
    """Run one measured case in an isolated cache database."""
    with tempfile.TemporaryDirectory() as temp_directory:
        directory = Path(temp_directory)
        origin = ControlledOrigin()
        cache = None
        if library == "hishel":
            client = _hishel_client(origin, directory)
        else:
            client, cache = _httpx_cache_client(
                origin,
                directory,
                tenant_keys=case_name == "custom-key",
            )
        try:
            steps = CASES[case_name](client, library)
        finally:
            client.close()
            if cache is not None:
                cache.close()
        return {
            "library": library,
            "case": case_name,
            "steps": steps,
            "origin_events": origin.events,
        }


async def _async_smoke_hishel(directory: Path) -> list[dict[str, Any]]:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"async", headers={"Cache-Control": "max-age=60"})

    storage = AsyncSqliteStorage(database_path=str(directory / "hishel-async.db"))
    transport = AsyncCacheTransport(
        next_transport=httpx.MockTransport(handler),
        storage=storage,
        rfc=CacheOptions(shared=True),
    )
    client = httpx.AsyncClient(transport=transport)
    try:
        return [
            _snapshot(await client.get(f"{BASE_URL}/async"), "hishel"),
            _snapshot(await client.get(f"{BASE_URL}/async"), "hishel"),
        ]
    finally:
        await client.aclose()


async def _async_smoke_httpx_cache(directory: Path) -> list[dict[str, Any]]:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"async", headers={"Cache-Control": "max-age=60"})

    cache = httpx_cache.SqliteCache(directory / "httpx-cache-async.db")
    client = httpx_cache.wrap(
        httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        cache=cache,
        policy="rfc9111",
        shared=True,
    )
    try:
        return [
            _snapshot(await client.get(f"{BASE_URL}/async"), "httpx-cache"),
            _snapshot(await client.get(f"{BASE_URL}/async"), "httpx-cache"),
        ]
    finally:
        await client.aclose()
        await cache.aclose()


def run_async_smoke(library: str) -> dict[str, Any]:
    """Run the minimal async hit/miss smoke test for one library."""
    with tempfile.TemporaryDirectory() as temp_directory:
        directory = Path(temp_directory)
        if library == "hishel":
            steps = asyncio.run(_async_smoke_hishel(directory))
        else:
            steps = asyncio.run(_async_smoke_httpx_cache(directory))
        return {"library": library, "case": "async-smoke", "steps": steps}


def probe_hishel_default_mode() -> dict[str, Any]:
    """Show what Hishel caches when RFC handling is not enabled."""
    with tempfile.TemporaryDirectory() as temp_directory:
        origin = ControlledOrigin()
        storage = SqliteStorage(database_path=str(Path(temp_directory) / "default.db"))
        transport = CacheTransport(
            next_transport=httpx.MockTransport(origin.handler),
            storage=storage,
        )
        client = httpx.Client(transport=transport)
        try:
            no_store = [
                _snapshot(client.get(f"{BASE_URL}/no-store"), "hishel"),
                _snapshot(client.get(f"{BASE_URL}/no-store"), "hishel"),
            ]
            auth = [
                _snapshot(
                    client.get(
                        f"{BASE_URL}/auth-private",
                        headers={"Authorization": "Bearer token"},
                    ),
                    "hishel",
                ),
                _snapshot(
                    client.get(
                        f"{BASE_URL}/auth-private",
                        headers={"Authorization": "Bearer token"},
                    ),
                    "hishel",
                ),
            ]
            vary = [
                _snapshot(
                    client.get(f"{BASE_URL}/vary", headers={"Accept-Language": language}),
                    "hishel",
                )
                for language in ("en", "es", "en")
            ]
        finally:
            client.close()

    def count(path: str) -> int:
        return len([event for event in origin.events if event["path"] == path])

    return {
        "no_store": {
            "second_from_cache": no_store[1]["from_cache"],
            "origin_requests": count("/no-store"),
        },
        "auth_private": {
            "second_from_cache": auth[1]["from_cache"],
            "origin_requests": count("/auth-private"),
        },
        "vary": {
            "bodies": [step["body_text"] for step in vary],
            "second_from_cache": vary[1]["from_cache"],
            "origin_requests": count("/vary"),
        },
    }


def probe_cachecontrol() -> dict[str, Any]:
    """Record the exact ways CacheControl fails when mounted on httpx."""
    result: dict[str, Any] = {
        "cachecontrol_version": version("cachecontrol"),
        "httpx_version": version("httpx"),
    }
    try:
        CacheControlAdapter(cache_dir="/tmp/http_cache")
    except Exception as error:
        result["cache_dir_error"] = f"{type(error).__name__}: {error}"
    try:
        httpx.Client(mount={"https://": CacheControlAdapter()})
    except Exception as error:
        result["mount_error"] = f"{type(error).__name__}: {error}"
    try:
        client = httpx.Client(mounts={"https://": CacheControlAdapter()})
        client.get("https://example.com")
    except Exception as error:
        result["transport_error"] = f"{type(error).__name__}: {error}"
    adapter = CacheControlAdapter()
    result["has_handle_request"] = hasattr(adapter, "handle_request")
    result["has_handle_async_request"] = hasattr(adapter, "handle_async_request")
    return result


def _case(results: list[dict[str, Any]], library: str, name: str) -> dict[str, Any]:
    return next(item for item in results if item["library"] == library and item["case"] == name)


def build_matrix(results: list[dict[str, Any]], async_results: list[dict[str, Any]]) -> dict[str, Any]:
    """Reduce raw case output to the comparison matrix used by the article."""
    matrix: dict[str, Any] = {}
    for library in LIBRARIES:
        fresh = _case(results, library, "fresh-hit")
        etag = _case(results, library, "etag-revalidation")
        last_modified = _case(results, library, "last-modified")
        no_headers = _case(results, library, "no-headers")
        no_store = _case(results, library, "no-store")
        vary = _case(results, library, "vary")
        auth = _case(results, library, "auth-private")
        no_cache = _case(results, library, "no-cache-refresh")
        redirect = _case(results, library, "redirect-chain")
        invalidation = _case(results, library, "unsafe-invalidation")
        stream = _case(results, library, "stream-early-close")
        ttl_zero = _case(results, library, "ttl-zero")
        custom_key = _case(results, library, "custom-key")
        async_smoke = next(item for item in async_results if item["library"] == library)
        get_events = [
            event for event in invalidation["origin_events"] if event["method"] == "GET"
        ]
        matrix[library] = {
            "fresh_hit": {
                "second_from_cache": fresh["steps"][1]["from_cache"],
                "origin_requests": len(fresh["origin_events"]),
            },
            "etag_revalidation": {
                "second_from_cache": etag["steps"][1]["from_cache"],
                "second_revalidated": etag["steps"][1]["revalidated"],
                "sent_if_none_match": etag["origin_events"][1]["if_none_match"],
                "revalidation_body_bytes": etag["origin_events"][1]["origin_body_bytes"],
                "body_bytes_not_downloaded": len(BODY),
            },
            "last_modified": {
                "second_from_cache": last_modified["steps"][1]["from_cache"],
                "second_revalidated": last_modified["steps"][1]["revalidated"],
                "sent_if_modified_since": last_modified["origin_events"][1].get("if_modified_since"),
                "revalidation_body_bytes": last_modified["origin_events"][1]["origin_body_bytes"],
                "body_bytes_not_downloaded": len(BODY),
            },
            "no_headers": {
                "second_from_cache": no_headers["steps"][1]["from_cache"],
                "second_revalidated": no_headers["steps"][1]["revalidated"],
                "origin_requests": len(no_headers["origin_events"]),
            },
            "no_store": {
                "second_from_cache": no_store["steps"][1]["from_cache"],
                "origin_requests": len(no_store["origin_events"]),
            },
            "vary": {
                "third_from_cache": vary["steps"][2]["from_cache"],
                "bodies": [step["body_text"] for step in vary["steps"]],
                "origin_requests": len(vary["origin_events"]),
            },
            "auth_private": {
                "second_from_cache": auth["steps"][1]["from_cache"],
                "origin_requests": len(auth["origin_events"]),
            },
            "no_cache_refresh": {
                "second_from_cache": no_cache["steps"][1]["from_cache"],
                "second_revalidated": no_cache["steps"][1]["revalidated"],
                "origin_requests": len(no_cache["origin_events"]),
            },
            "redirect_chain": {
                "second_final_from_cache": redirect["steps"][1]["from_cache"],
                "origin_requests_after_two_final_responses": len(redirect["origin_events"]),
                "history_length": redirect["steps"][0]["history"],
            },
            "unsafe_invalidation": {
                "get_after_post_from_cache": invalidation["steps"][3]["from_cache"],
                "origin_get_requests": len(get_events),
            },
            "stream_early_close": {
                "second_from_cache": stream["steps"][1]["from_cache"],
                "third_from_cache": stream["steps"][2]["from_cache"],
                "origin_requests": len(stream["origin_events"]),
            },
            "ttl_zero": {
                "override_from_cache": ttl_zero["steps"][0]["from_cache"],
                "next_normal_from_cache": ttl_zero["steps"][1]["from_cache"],
                "origin_requests": len(ttl_zero["origin_events"]),
            },
            "custom_key": {
                "third_from_cache": custom_key["steps"][2]["from_cache"],
                "bodies": [step["body_text"] for step in custom_key["steps"]],
                "origin_requests": len(custom_key["origin_events"]),
            },
            "async_smoke": {
                "second_from_cache": async_smoke["steps"][1]["from_cache"],
            },
        }
    return matrix


def _existing_measured_at(path: Path) -> str:
    if not path.exists():
        return date.today().isoformat()
    try:
        existing = json.loads(path.read_text(encoding="utf-8"))
        return existing["methodology"]["measured_at"]
    except (KeyError, json.JSONDecodeError):
        return date.today().isoformat()


def format_run_log(document: dict[str, Any]) -> str:
    """Format the canonical console summary without volatile timestamps."""
    lines = [
        f"measured_at={document['methodology']['measured_at']}",
        f"python={document['methodology']['python']}",
        f"platform={document['methodology']['platform']}",
        "cachecontrol_probe:",
        f"  cache_dir_error={document['cachecontrol_probe']['cache_dir_error']}",
        f"  mount_error={document['cachecontrol_probe']['mount_error']}",
        f"  transport_error={document['cachecontrol_probe']['transport_error']}",
        "hishel_default_mode_probe:",
        f"  no_store second_from_cache={document['hishel_default_mode_probe']['no_store']['second_from_cache']} origin_requests={document['hishel_default_mode_probe']['no_store']['origin_requests']}",
        f"  auth_private second_from_cache={document['hishel_default_mode_probe']['auth_private']['second_from_cache']} origin_requests={document['hishel_default_mode_probe']['auth_private']['origin_requests']}",
        f"  vary bodies={document['hishel_default_mode_probe']['vary']['bodies']} second_from_cache={document['hishel_default_mode_probe']['vary']['second_from_cache']} origin_requests={document['hishel_default_mode_probe']['vary']['origin_requests']}",
    ]
    for library in LIBRARIES:
        data = document["matrix"][library]
        lines.extend(
            [
                f"{library}:",
                f"  fresh_hit second_from_cache={data['fresh_hit']['second_from_cache']} origin_requests={data['fresh_hit']['origin_requests']}",
                f"  etag if_none_match={data['etag_revalidation']['sent_if_none_match']} revalidation_body_bytes={data['etag_revalidation']['revalidation_body_bytes']}",
                f"  last_modified if_modified_since={data['last_modified']['sent_if_modified_since']} revalidation_body_bytes={data['last_modified']['revalidation_body_bytes']}",
                f"  no_headers second_from_cache={data['no_headers']['second_from_cache']} origin_requests={data['no_headers']['origin_requests']}",
                f"  no_store second_from_cache={data['no_store']['second_from_cache']} origin_requests={data['no_store']['origin_requests']}",
                f"  vary bodies={data['vary']['bodies']} third_from_cache={data['vary']['third_from_cache']}",
                f"  auth_private second_from_cache={data['auth_private']['second_from_cache']} origin_requests={data['auth_private']['origin_requests']}",
                f"  unsafe_invalidation get_after_post_from_cache={data['unsafe_invalidation']['get_after_post_from_cache']} origin_get_requests={data['unsafe_invalidation']['origin_get_requests']}",
                f"  stream second_from_cache={data['stream_early_close']['second_from_cache']} third_from_cache={data['stream_early_close']['third_from_cache']} origin_requests={data['stream_early_close']['origin_requests']}",
                f"  custom_key bodies={data['custom_key']['bodies']} third_from_cache={data['custom_key']['third_from_cache']}",
                f"  async_smoke second_from_cache={data['async_smoke']['second_from_cache']}",
            ]
        )
    return "\n".join(lines) + "\n"


def main() -> None:
    """Run every scenario and write the canonical measured outputs."""
    OUTPUTS.mkdir(exist_ok=True)
    results = [
        run_case(library, case_name)
        for library in LIBRARIES
        for case_name in CASES
    ]
    async_results = [run_async_smoke(library) for library in LIBRARIES]

    for library in LIBRARIES:
        path = OUTPUTS / f"{library}-cases.jsonl"
        rows = [item for item in results if item["library"] == library]
        rows.append(next(item for item in async_results if item["library"] == library))
        path.write_text(
            "".join(json.dumps(row, sort_keys=True) + "\n" for row in rows),
            encoding="utf-8",
        )

    matrix_path = OUTPUTS / "cache-matrix.json"
    measured_at = _existing_measured_at(matrix_path)
    document = {
        "methodology": {
            "measured_at": measured_at,
            "python": platform.python_version(),
            "platform": platform.system(),
            "origin": "controlled httpx.MockTransport; no external network",
            "versions": {
                "httpx": version("httpx"),
                "hishel": version("hishel"),
                "httpx-cache": version("httpx-cache"),
                "cachecontrol": version("cachecontrol"),
            },
        },
        "cachecontrol_probe": probe_cachecontrol(),
        "hishel_default_mode_probe": probe_hishel_default_mode(),
        "matrix": build_matrix(results, async_results),
    }
    matrix_path.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    run_log = format_run_log(document)
    (OUTPUTS / "run-log.txt").write_text(run_log, encoding="utf-8")
    print(run_log, end="")


if __name__ == "__main__":
    main()
