"""Record once with httpx-cache, then replay without touching the transport."""

import tempfile
from pathlib import Path

import httpx
import httpx_cache


def origin(request: httpx.Request) -> httpx.Response:
    return httpx.Response(200, json={"rate": "1.0"})


def forbidden_transport(request: httpx.Request) -> httpx.Response:
    raise AssertionError("replay mode reached the upstream transport")


with tempfile.TemporaryDirectory() as directory:
    cassette_path = Path(directory) / "cassette.db"

    recording_cache = httpx_cache.SqliteCache(cassette_path)
    recording = httpx_cache.wrap(
        httpx.Client(transport=httpx.MockTransport(origin)),
        cache=recording_cache,
        policy="force",
        ttl=3600,
    )
    recorded = recording.get("https://api.example.test/rate")
    recording.close()
    recording_cache.close()

    replay_cache = httpx_cache.SqliteCache(cassette_path)
    replaying = httpx_cache.wrap(
        httpx.Client(transport=httpx.MockTransport(forbidden_transport)),
        cache=replay_cache,
        policy="replay",
    )
    replayed = replaying.get("https://api.example.test/rate")
    replaying.close()
    replay_cache.close()

    print(f"recorded={recorded.text} from_cache={recorded.extensions['from_cache']}")
    print(f"replayed={replayed.text} from_cache={replayed.extensions['from_cache']}")
