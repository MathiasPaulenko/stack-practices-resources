"""Evidence harness: runs the experiments the page cites and writes evidence/.

Requires the lab Redis (docker compose up -d redis). Everything the page
shows comes from one run of this script — never edited by hand.

  python run_evidence.py
"""

import asyncio
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import redis
import redis.asyncio as aioredis

from memory_bucket import MemoryTokenBucket
from naive_bucket import naive_check
from token_bucket_redis import AsyncRedisTokenBucket, RedisTokenBucket

EVIDENCE = Path(__file__).parent / "evidence"
REDIS_URL = "redis://localhost:6379/0"


def compose(*args):
    return subprocess.run(
        ["docker", "compose", *args],
        cwd=Path(__file__).parent, capture_output=True, text=True, check=True,
    )


def flush():
    redis.Redis.from_url(REDIS_URL, decode_responses=True).flushdb()


def _wait_port(port, timeout=15):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            import socket
            socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
            return True
        except OSError:
            time.sleep(0.3)
    return False


def _capture_server(cmd, port, path, requests_count, label):
    """Launch a real server, hit it over real HTTP, record every response."""
    import httpx

    proc = subprocess.Popen(cmd, cwd=Path(__file__).parent,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        if not _wait_port(port):
            raise RuntimeError(f"{label} server did not start")
        lines = []
        with httpx.Client() as client:
            for i in range(1, requests_count + 1):
                r = client.get(f"http://127.0.0.1:{port}{path}")
                lines.append(f"GET {path}  (request {i})")
                lines.append(f"  HTTP/1.1 {r.status_code}")
                lines.append(f"  rateLimit-policy: {r.headers.get('ratelimit-policy')}")
                lines.append(f"  rateLimit:        {r.headers.get('ratelimit')}")
                if r.headers.get("retry-after"):
                    lines.append(f"  retry-after:      {r.headers.get('retry-after')}")
                if r.status_code == 429:
                    body = r.json()
                    detail = body.get("detail", body)
                    lines.append(f"  body: {json.dumps(detail)}")
                lines.append("")
        return lines
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


def experiment_burst_headers():
    """Both apps against the same real Redis, over real HTTP."""
    flush()
    fastapi_lines = _capture_server(
        [sys.executable, "-m", "uvicorn", "examples.fastapi_example:app", "--port", "8123"],
        8123, "/search", 7, "fastapi",
    )
    flush()
    flask_lines = _capture_server(
        [sys.executable, "-m", "flask", "--app", "examples.flask_example", "run", "--port", "8124"],
        8124, "/search", 7, "flask",
    )
    nl = chr(10)
    out = ("=== FastAPI (uvicorn) + Redis 8 ===" + nl + nl + nl.join(fastapi_lines)
           + nl + "=== Flask + Redis 8 ===" + nl + nl + nl.join(flask_lines))
    (EVIDENCE / "burst-headers.txt").write_text(out, encoding="utf-8")
    return fastapi_lines


async def _race_trial(client, atomic, trials_key):
    await client.delete(trials_key)
    if atomic:
        bucket = AsyncRedisTokenBucket(client, capacity=10, refill_rate=0.01, scope="race")
        results = await asyncio.gather(*(bucket.check("same-client") for _ in range(200)))
        return sum(1 for r in results if r.allowed)
    results = await asyncio.gather(
        *(naive_check(client, trials_key, capacity=10) for _ in range(200))
    )
    return sum(results)


def experiment_race(trials=20):
    """Naive read-modify-write vs atomic Lua, same concurrent load."""

    async def run():
        client = aioredis.Redis.from_url(REDIS_URL, decode_responses=True, max_connections=300)
        await client.flushdb()
        out = {"naive": [], "atomic": []}
        for _ in range(trials):
            out["naive"].append(await _race_trial(client, False, "rl:naive"))
        for _ in range(trials):
            out["atomic"].append(await _race_trial(client, True, "rl:race:same-client"))
        await client.aclose()
        return out

    counts = asyncio.run(run())
    result = {
        "setup": "capacity 10, refill 0.01/s, 200 concurrent requests on one key, 20 trials each",
        "naive_allowed_per_trial": counts["naive"],
        "atomic_allowed_per_trial": counts["atomic"],
        "naive_min": min(counts["naive"]),
        "naive_max": max(counts["naive"]),
        "atomic_min": min(counts["atomic"]),
        "atomic_max": max(counts["atomic"]),
        "nominal_limit": 10,
    }
    (EVIDENCE / "race.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def experiment_multiworker():
    """4 independent in-memory limiters round-robin vs one shared Redis bucket."""
    flush()
    workers = [MemoryTokenBucket(capacity=10, refill_rate=0.01) for _ in range(4)]
    memory_passed = 0
    for i in range(40):
        if workers[i % 4].check("same-client"):
            memory_passed += 1

    client = redis.Redis.from_url(REDIS_URL, decode_responses=True)
    bucket = RedisTokenBucket(client, capacity=10, refill_rate=0.01, scope="shared")
    redis_passed = sum(1 for _ in range(40) if bucket.check("same-client").allowed)

    result = {
        "setup": "limit 10 per client, 40 requests round-robin across 4 workers, refill ~0",
        "memory_workers_passed": memory_passed,
        "redis_shared_passed": redis_passed,
        "nominal_limit": 10,
    }
    (EVIDENCE / "multiworker.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return result


def experiment_outage():
    """Pause the Redis container mid-traffic: fail-open vs fail-closed."""
    flush()
    client = redis.Redis.from_url(REDIS_URL, decode_responses=True, socket_timeout=1)
    fail_open = RedisTokenBucket(client, capacity=5, refill_rate=1.0, scope="out-open", on_error="allow")
    fail_closed = RedisTokenBucket(client, capacity=5, refill_rate=1.0, scope="out-closed", on_error="deny")

    log = []
    log.append(f"before outage, fail-open allows:   {fail_open.check('c').allowed}")
    log.append(f"before outage, fail-closed allows: {fail_closed.check('c').allowed}")

    compose("pause", "redis")
    time.sleep(0.3)
    try:
        open_result = fail_open.check("c").allowed
    except Exception as exc:
        open_result = f"raised {type(exc).__name__}"
    try:
        closed_result = fail_closed.check("c").allowed
    except Exception as exc:
        closed_result = f"raised {type(exc).__name__}"
    log.append(f"during outage, fail-open:          {open_result}")
    log.append(f"during outage, fail-closed:        {closed_result}")
    compose("unpause", "redis")
    time.sleep(0.5)

    client2 = redis.Redis.from_url(REDIS_URL, decode_responses=True, socket_timeout=1)
    recovered = RedisTokenBucket(client2, capacity=5, refill_rate=1.0, scope="out-open", on_error="allow")
    log.append(f"after recovery, allows again:      {recovered.check('c').allowed}")

    text = "\n".join(log) + "\n"
    (EVIDENCE / "outage.txt").write_text(text, encoding="utf-8")
    return log


def write_manifest():
    from importlib.metadata import version as pkg_version

    redis_version = subprocess.run(
        ["docker", "exec", "rl-lab-redis", "redis-cli", "INFO", "server"],
        capture_output=True, text=True,
    ).stdout
    version = next(
        (l.split(":")[1].strip() for l in redis_version.splitlines() if l.startswith("redis_version")),
        "unknown",
    )
    manifest = {
        "methodology": {
            "measuredAt": time.strftime("%Y-%m-%d"),
            "platform": platform.platform(),
            "python": sys.version.split()[0],
            "redis_server": version,
            "redis_py": redis.__version__,
            "flask": pkg_version("flask"),
            "fastapi": pkg_version("fastapi"),
            "harness": "python run_evidence.py with docker compose up -d redis",
        }
    }
    (EVIDENCE / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def main():
    EVIDENCE.mkdir(exist_ok=True)
    print("== burst + headers ==")
    for line in experiment_burst_headers()[:12]:
        print(line)
    print("== race ==")
    race = experiment_race()
    print(json.dumps({k: race[k] for k in ("naive_min", "naive_max", "atomic_min", "atomic_max")}, indent=2))
    print("naive trials: ", race["naive_allowed_per_trial"])
    print("atomic trials:", race["atomic_allowed_per_trial"])
    print("== multiworker ==")
    print(json.dumps(experiment_multiworker(), indent=2))
    print("== outage ==")
    for line in experiment_outage():
        print(line)
    write_manifest()
    print("evidence written to", EVIDENCE)


if __name__ == "__main__":
    main()
