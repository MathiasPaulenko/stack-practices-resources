"""Per-request TTL and tenant cache-key overrides with a controlled origin."""

import tempfile
from pathlib import Path

import httpx

from cached_client import build_cache_client, cache_status


def origin(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/tenant":
        tenant = request.headers.get("x-tenant", "none")
        return httpx.Response(
            200,
            content=tenant,
            headers={"Cache-Control": "public, max-age=60"},
        )
    return httpx.Response(200, content=b"ttl", headers={"Cache-Control": "max-age=3600"})


with tempfile.TemporaryDirectory() as directory:
    transport = httpx.MockTransport(origin)
    with build_cache_client(
        Path(directory) / "cache.db",
        next_transport=transport,
    ) as client:
        override = client.get(
            "https://api.example.test/ttl",
            extensions={"caching": {"ttl": 0}},
        )
        normal = client.get("https://api.example.test/ttl")
        print(
            "ttl_override "
            f"first={cache_status(override)['from_cache']} "
            f"next={cache_status(normal)['from_cache']}"
        )

        tenant_statuses = []
        for tenant in ("tenant-a", "tenant-b", "tenant-a"):
            response = client.get(
                "https://api.example.test/tenant",
                headers={"X-Tenant": tenant},
                extensions={"caching": {"key": f"{tenant}:tenant"}},
            )
            tenant_statuses.append(cache_status(response)["from_cache"])
        print(f"tenant_keys={tenant_statuses}")
