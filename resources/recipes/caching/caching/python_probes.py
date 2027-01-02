import asyncio
import json
import platform
import sys
import threading
import time
from decimal import Decimal
from functools import cache, lru_cache
from pathlib import Path

from cachetools import TTLCache
from cachetools import Cache
from cachetools.keys import hashkey

sys.path.insert(0, str(Path(__file__).resolve().parent / "examples"))
from python_memoize_bounded import memoize_ttl


def record(probes, probe_id, probe, expected, observed, passed, details):
    item = {
        "id": probe_id,
        "runtime": "python",
        "probe": probe,
        "expected": expected,
        "observed": observed,
        "pass": bool(passed),
        "details": details,
    }
    probes.append(item)
    print(f"{probe_id}: pass={item['pass']} expected={expected} observed={observed}")


def probe_kwargs_order(probes):
    calls = 0

    @lru_cache(maxsize=None)
    def add(a, b):
        nonlocal calls
        calls += 1
        return a + b

    add(a=1, b=2)
    add(b=2, a=1)
    entries = add.cache_info().currsize
    normalized = hashkey(a=1, b=2) == hashkey(b=2, a=1)
    observed = f"functoolsEntries={entries}; cachetoolsHashkeyNormalized={normalized}"
    record(
        probes,
        "python-kwargs-order",
        "keys",
        "functools stores both keyword orders; cachetools hashkey normalizes them",
        observed,
        entries == 2 and normalized,
        {"loaderCalls": calls, "entries": entries, "hashkeyNormalized": normalized},
    )


def probe_typed_key(probes):
    @lru_cache(maxsize=None)
    def untyped(value):
        return value

    @lru_cache(maxsize=None, typed=True)
    def typed(value):
        return value

    untyped(1)
    untyped(1.0)
    int_float_entries = untyped.cache_info().currsize
    untyped.cache_clear()
    untyped(1.0)
    untyped(Decimal("1"))
    float_decimal_entries = untyped.cache_info().currsize
    typed(1.0)
    typed(Decimal("1"))
    typed_entries = typed.cache_info().currsize
    observed = (
        f"intFloatEntries={int_float_entries}; "
        f"floatDecimalEntries={float_decimal_entries}; typedTrueEntries={typed_entries}"
    )
    passed = int_float_entries == 2 and float_decimal_entries == 1 and typed_entries == 2
    record(
        probes,
        "python-typed-key",
        "keys",
        "CPython typed=False separates int/float but shares float/Decimal('1'); typed=True separates both",
        observed,
        passed,
        {
            "intFloatEntries": int_float_entries,
            "floatDecimalEntries": float_decimal_entries,
            "typedTrueEntries": typed_entries,
        },
    )


def probe_unhashable_key(probes):
    calls = 0

    @lru_cache(maxsize=None)
    def load(value):
        nonlocal calls
        calls += 1
        return len(value)

    try:
        load([1, 2, 3])
        error = "none"
    except TypeError as exc:
        error = type(exc).__name__
    observed = f"error={error}; loaderCalls={calls}"
    record(
        probes,
        "python-unhashable-key",
        "keys",
        "an unhashable argument raises TypeError before the function body runs",
        observed,
        error == "TypeError" and calls == 0,
        {"error": error, "loaderCalls": calls},
    )


def probe_none_result(probes):
    calls = 0

    @memoize_ttl(maxsize=8, ttl_seconds=60)
    def load_none():
        nonlocal calls
        calls += 1
        return None

    first = load_none()
    second = load_none()
    none_memoized = first is None and second is None and calls == 1
    observed = f"firstIsNone={first is None}; secondIsNone={second is None}; loaderCalls={calls}"
    record(
        probes,
        "python-none-result",
        "keys",
        "None is memoized as an ordinary value because a miss is detected by KeyError",
        observed,
        none_memoized,
        {"firstIsNone": first is None, "secondIsNone": second is None, "loaderCalls": calls},
    )


def probe_mutable_result(probes):
    @lru_cache(maxsize=None)
    def poisonous_load():
        return {"items": []}

    first = poisonous_load()
    first["items"].append("mutated by first caller")
    poisoned = poisonous_load()["items"] == ["mutated by first caller"]

    shared_result = {"items": []}

    @memoize_ttl(maxsize=8, ttl_seconds=60)
    def isolated_load():
        return shared_result

    isolated_first = isolated_load()
    isolated_first["items"].append("mutated by first caller")
    first_caller_isolated = isolated_load()["items"] == []

    isolated_second = isolated_load()
    isolated_second["items"].append("mutated by second caller")
    read_isolated = isolated_load()["items"] == []

    shared_result["items"].append("mutated by loader owner")
    write_isolated = isolated_load()["items"] == []

    isolated = first_caller_isolated and read_isolated and write_isolated
    observed = (
        f"poisoned={poisoned}; firstCallerIsolated={first_caller_isolated}; "
        f"readIsolated={read_isolated}; writeIsolated={write_isolated}"
    )
    record(
        probes,
        "python-mutable-result",
        "mutable-result",
        "a cached mutable object is shared unless the memoizer copies on write and read",
        observed,
        poisoned and isolated,
        {
            "poisoned": poisoned,
            "firstCallerIsolated": first_caller_isolated,
            "readIsolated": read_isolated,
            "writeIsolated": write_isolated,
            "isolatedCopyUnchanged": isolated,
        },
    )


def probe_memory_bound(probes):
    @cache
    def unbounded(value):
        return value

    @lru_cache(maxsize=3)
    def bounded(value):
        return value

    now = [0.0]
    ttl_cache = TTLCache(maxsize=3, ttl=100.0, timer=lambda: now[0])
    for value in range(5):
        unbounded(value)
        bounded(value)
        ttl_cache[value] = value

    unbounded_entries = unbounded.cache_info().currsize
    bounded_entries = bounded.cache_info().currsize
    ttl_entries = len(ttl_cache)

    artifact_calls = 0

    @memoize_ttl(maxsize=3, ttl_seconds=60)
    def artifact_load(value):
        nonlocal artifact_calls
        artifact_calls += 1
        return {"value": value}

    for value in range(5):
        artifact_load(value)
    artifact_load(0)
    artifact_load(4)
    artifact_evicts_beyond_max = artifact_calls == 6

    observed = (
        f"unboundedEntries={unbounded_entries}; "
        f"lruEntries={bounded_entries}; ttlEntries={ttl_entries}; "
        f"artifactLoaderCalls={artifact_calls}"
    )
    record(
        probes,
        "python-memory-bound",
        "memory-bounds",
        "unbounded keeps five entries; maxsize=3 keeps three in the library and the copyable artifact",
        observed,
        unbounded_entries == 5
        and bounded_entries == 3
        and ttl_entries == 3
        and artifact_evicts_beyond_max,
        {
            "unboundedEntries": unbounded_entries,
            "lruEntries": bounded_entries,
            "ttlEntries": ttl_entries,
            "artifactLoaderCalls": artifact_calls,
            "artifactEvictsBeyondMax": artifact_evicts_beyond_max,
        },
    )


def probe_ttl_semantics(probes):
    now = [0.0]
    ttl_cache = TTLCache(maxsize=3, ttl=10.0, timer=lambda: now[0])
    ttl_cache["key"] = "value"
    before_expiry = ttl_cache.get("key")
    now[0] = 11.0
    physical_before_read = Cache.__len__(ttl_cache)
    visible_after_expiry = ttl_cache.get("key") is not None
    physical_after_read = Cache.__len__(ttl_cache)
    physical_after_len = len(ttl_cache)
    observed = (
        f"beforeExpiry={before_expiry!r}; physicalBeforeRead={physical_before_read}; "
        f"visibleAfterExpiry={visible_after_expiry}; physicalAfterRead={physical_after_read}; "
        f"physicalAfterLen={physical_after_len}"
    )
    record(
        probes,
        "python-ttl-semantics",
        "ttl",
        "expired values are invisible before the entry is physically removed",
        observed,
        before_expiry == "value"
        and physical_before_read == 1
        and not visible_after_expiry
        and physical_after_read == 1
        and physical_after_len == 0,
        {
            "physicalBeforeRead": physical_before_read,
            "visibleAfterExpiry": visible_after_expiry,
            "physicalAfterRead": physical_after_read,
            "physicalAfterLen": physical_after_len,
        },
    )


def probe_concurrent_coalescing(probes):
    workers = 5
    naive_cache = {}
    naive_calls = 0
    count_lock = threading.Lock()
    barrier = threading.Barrier(workers)

    def naive_loader():
        nonlocal naive_calls
        with count_lock:
            naive_calls += 1
        barrier.wait(timeout=2)
        return {"value": 42}

    def naive_worker():
        if "key" not in naive_cache:
            naive_cache["key"] = naive_loader()
        return naive_cache["key"]

    threads = [threading.Thread(target=naive_worker) for _ in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=3)

    lru_calls = 0
    lru_barrier = threading.Barrier(workers)

    @lru_cache(maxsize=None)
    def shared_lru_load():
        nonlocal lru_calls
        with count_lock:
            lru_calls += 1
        lru_barrier.wait(timeout=2)
        return {"value": 42}

    threads = [threading.Thread(target=shared_lru_load) for _ in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=3)

    coalesced_calls = 0

    @memoize_ttl(maxsize=8, ttl_seconds=60)
    def coalesced_load():
        nonlocal coalesced_calls
        coalesced_calls += 1
        time.sleep(0.05)
        return {"value": 42}

    threads = [threading.Thread(target=coalesced_load) for _ in range(workers)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=3)

    observed = (
        f"lruCacheLoaderCalls={lru_calls}; naiveLoaderCalls={naive_calls}; "
        f"coalescedLoaderCalls={coalesced_calls}"
    )
    record(
        probes,
        "python-concurrent-coalescing",
        "concurrency",
        "five racing callers run five lru_cache or naive loads but one coalesced load",
        observed,
        lru_calls == workers and naive_calls == workers and coalesced_calls == 1,
        {
            "workers": workers,
            "lruCacheLoaderCalls": lru_calls,
            "naiveLoaderCalls": naive_calls,
            "coalescedLoaderCalls": coalesced_calls,
        },
    )


def probe_async_coroutine_reuse(probes):
    async def run_probe():
        loader_calls = 0

        async def loader():
            nonlocal loader_calls
            loader_calls += 1
            await asyncio.sleep(0)
            return 42

        coroutine_cache = {}

        async def cache_coroutine_object():
            if "key" not in coroutine_cache:
                coroutine_cache["key"] = loader()
            return await coroutine_cache["key"]

        await cache_coroutine_object()
        try:
            await cache_coroutine_object()
            reuse_error = "none"
        except RuntimeError as exc:
            reuse_error = str(exc)

        task_calls = 0

        async def task_loader():
            nonlocal task_calls
            task_calls += 1
            await asyncio.sleep(0.01)
            return 42

        task_cache = {}

        async def cache_task():
            if "key" not in task_cache:
                task_cache["key"] = asyncio.create_task(task_loader())
            return await task_cache["key"]

        await asyncio.gather(*(cache_task() for _ in range(5)))
        return reuse_error, task_calls

    reuse_error, task_calls = asyncio.run(run_probe())
    observed = f"coroutineReuseError={reuse_error!r}; taskLoaderCalls={task_calls}"
    record(
        probes,
        "python-async-coroutine-reuse",
        "async",
        "a stored coroutine cannot be awaited twice; a stored Task can be shared",
        observed,
        "cannot reuse already awaited coroutine" in reuse_error and task_calls == 1,
        {"coroutineReuseError": reuse_error, "taskLoaderCalls": task_calls},
    )


def main():
    probes = []
    probe_kwargs_order(probes)
    probe_typed_key(probes)
    probe_unhashable_key(probes)
    probe_none_result(probes)
    probe_mutable_result(probes)
    probe_memory_bound(probes)
    probe_ttl_semantics(probes)
    probe_concurrent_coalescing(probes)
    probe_async_coroutine_reuse(probes)

    payload = {
        "runtime": "python",
        "version": platform.python_version(),
        "libraries": {"cachetools": __import__("cachetools").__version__},
        "probes": probes,
    }
    out = Path(__file__).resolve().parent / "build" / "python-results.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote={out.name}; probes={len(probes)}")


if __name__ == "__main__":
    main()
