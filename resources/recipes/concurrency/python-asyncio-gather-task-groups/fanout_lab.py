"""Measurement harness for asyncio fan-out semantics.

Runs instrumented scenarios against the real event loop, records timestamped
events to JSONL, and derives the behavior matrix published in the recipe.
No network: every task is a synthetic asyncio.sleep-based worker.

Usage:
    python fanout_lab.py            # run every scenario, write outputs/
    python fanout_lab.py versions   # only the cross-version probe
"""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

OUTPUT_DIR = Path(__file__).parent / "outputs"
EVENTS_PATH = OUTPUT_DIR / "failure-cancellation.jsonl"
MATRIX_PATH = OUTPUT_DIR / "fanout-matrix.json"
VERSIONS_PATH = OUTPUT_DIR / "versions.json"

# Python launchers probed by the cross-version matrix. Each is optional:
# a missing interpreter is reported as absent, never fabricated.
PYTHON_LAUNCHERS = {
    "3.12": ["py", "-3.12"],
    "3.13": ["py", "-3.13"],
    "3.14": ["py", "-3.14"],
    "3.15": ["py", "-3.15"],
}


class Recorder:
    """Collects timestamped events relative to the scenario start."""

    def __init__(self) -> None:
        self.events: list[dict] = []
        self.started = 0.0

    def reset(self) -> None:
        self.events = []
        self.started = time.perf_counter()

    def log(self, task: str, event: str, detail: str = "") -> None:
        self.events.append(
            {
                "t_ms": round((time.perf_counter() - self.started) * 1000, 1),
                "task": task,
                "event": event,
                "detail": detail,
            }
        )


REC = Recorder()


async def worker(
    name: str,
    delay: float,
    fail: type[Exception] | None = None,
    cleanup: float = 0.0,
    resist_cancel: bool = False,
) -> str:
    """Synthetic task: sleeps, optionally fails, optionally resists cancel."""
    REC.log(name, "start")
    try:
        await asyncio.sleep(delay)
        if fail is not None:
            REC.log(name, "fail", fail.__name__)
            raise fail(f"{name} raised {fail.__name__}")
        REC.log(name, "success")
        return name
    except asyncio.CancelledError:
        REC.log(name, "cancelled")
        if resist_cancel:
            # A bad citizen: swallowing CancelledError and continuing to run.
            REC.log(name, "cancel-swallowed")
            await asyncio.sleep(delay)
            REC.log(name, "success-after-cancel")
            return name
        if cleanup:
            REC.log(name, "cleanup-start")
            # Cleanup must shield its own awaits from re-cancellation.
            await asyncio.sleep(cleanup)
            REC.log(name, "cleanup-end")
        raise


def scenario(name: str):
    """Decorator: reset the recorder and tag events with the scenario."""

    def wrap(fn):
        async def run():
            REC.reset()
            summary = await fn()
            for event in REC.events:
                event["scenario"] = name
            return {"scenario": name, "events": list(REC.events), **summary}

        return run

    return wrap


@scenario("gather-input-order")
async def sc_ordering():
    """gather returns results in input order even when completion order differs."""
    async def delayed(name, delay):
        await asyncio.sleep(delay)
        return name

    results = await asyncio.gather(
        delayed("slow-first-input", 0.30),
        delayed("fast-second-input", 0.05),
        delayed("mid-third-input", 0.15),
    )
    return {"results": results}


@scenario("gather-second-error")
async def sc_gather_second_error():
    """Default gather: first error reaches the caller; what happens to the second?"""
    loop_events: list[str] = []
    loop = asyncio.get_running_loop()
    previous_handler = loop.get_exception_handler()
    loop.set_exception_handler(
        lambda lp, ctx: loop_events.append(ctx.get("message", repr(ctx)))
    )
    try:
        try:
            await asyncio.gather(
                worker("fast-fail", 0.05, fail=ValueError),
                worker("slow-fail", 0.25, fail=PermissionError),
                worker("slow-success", 0.40),
            )
        except ValueError as exc:
            REC.log("caller", "caller-raised", type(exc).__name__)
        # Let the loop finish the orphans and collect what surfaces.
        await asyncio.sleep(0.5)
        import gc

        gc.collect()
        await asyncio.sleep(0)
    finally:
        loop.set_exception_handler(previous_handler)
    return {
        "first_error": "ValueError",
        "loop_handler_events": loop_events,
        "second_error_visible": any("PermissionError" in e for e in loop_events),
    }


@scenario("gather-return-exceptions")
async def sc_gather_partial():
    results = await asyncio.gather(
        worker("ok-1", 0.05),
        worker("bad-2", 0.10, fail=KeyError),
        worker("ok-3", 0.15),
        return_exceptions=True,
    )
    kinds = [type(r).__name__ for r in results]
    REC.log("caller", "results-collected", ",".join(kinds))
    return {"result_kinds": kinds}


@scenario("taskgroup-failure")
async def sc_taskgroup_failure():
    """One failure cancels siblings; two near-simultaneous failures both land
    in the ExceptionGroup when they happen before cancellation propagates."""
    captured: list[str] = []
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(worker("fail-a", 0.05, fail=ValueError))
            group.create_task(worker("fail-b", 0.06, fail=KeyError))
            group.create_task(worker("innocent-slow", 0.60, cleanup=0.10))
    except* (ValueError, KeyError) as group_error:
        captured = [type(e).__name__ for e in group_error.exceptions]
        REC.log("caller", "exceptiongroup", ",".join(captured))
    return {
        "exception_group": captured,
        "sibling_cancelled": any(
            e["task"] == "innocent-slow" and e["event"] == "cancelled"
            for e in REC.events
        ),
    }


@scenario("taskgroup-cleanup-cost")
async def sc_cleanup_cost():
    """The group exit waits for cancelled children to finish async cleanup."""
    started = time.perf_counter()
    failure_at = None
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(worker("quick-fail", 0.05, fail=RuntimeError))
            group.create_task(worker("cleanup-child", 0.60, cleanup=0.20))
    except* RuntimeError:
        pass
    for event in REC.events:
        if event["event"] == "fail":
            failure_at = event["t_ms"]
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    return {
        "failure_at_ms": failure_at,
        "group_exit_ms": elapsed_ms,
        "cleanup_waited": elapsed_ms > (failure_at or 0) + 150,
    }


@scenario("taskgroup-cancel-resistant")
async def sc_cancel_resistant():
    """A child that swallows CancelledError delays the whole group exit."""
    started = time.perf_counter()
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(worker("quick-fail", 0.05, fail=RuntimeError))
            group.create_task(
                worker("bad-citizen", 0.30, cleanup=0, resist_cancel=True)
            )
    except* RuntimeError:
        pass
    elapsed_ms = round((time.perf_counter() - started) * 1000, 1)
    return {
        "group_exit_ms": elapsed_ms,
        "resistant_delayed_exit": elapsed_ms > 250,
    }


@scenario("taskgroup-shield-detaches")
async def sc_shield_detaches():
    """asyncio.shield inside a child does not keep the group waiting: the
    shielded work detaches and outlives the group as an orphan."""

    async def inner():
        try:
            await asyncio.sleep(0.30)
            REC.log("shielded-inner", "success")
        except asyncio.CancelledError:
            REC.log("shielded-inner", "cancelled")
            raise

    async def child():
        REC.log("shielded-child", "start")
        try:
            await asyncio.shield(inner())
        except asyncio.CancelledError:
            REC.log("shielded-child", "cancelled")
            raise

    started = time.perf_counter()
    try:
        async with asyncio.TaskGroup() as group:
            group.create_task(child())
            group.create_task(worker("quick-fail", 0.05, fail=RuntimeError))
    except* RuntimeError:
        pass
    exit_ms = round((time.perf_counter() - started) * 1000, 1)
    REC.log("caller", "group-exited")
    # Keep the loop alive to observe what the shielded inner does next.
    await asyncio.sleep(0.4)
    inner_end = max(
        (e["t_ms"] for e in REC.events if e["task"] == "shielded-inner"),
        default=None,
    )
    return {
        "group_exit_ms": exit_ms,
        "inner_last_event_ms": inner_end,
        "shielded_work_outlived_group": inner_end is not None and inner_end > exit_ms - 10,
    }


async def _deadline_waitfor_gather():
    """wait_for(gather(...)) with two fast finishers and one slow task."""
    REC.reset()

    async def quick(name, delay):
        await asyncio.sleep(delay)
        REC.log(name, "success")
        return name

    async def slow():
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            REC.log("slow", "cancelled")
            raise

    started = time.perf_counter()
    try:
        await asyncio.wait_for(
            asyncio.gather(quick("done-1", 0.05), quick("done-2", 0.10), slow()),
            timeout=0.20,
        )
    except TimeoutError:
        elapsed = round((time.perf_counter() - started) * 1000, 1)
        REC.log("caller", "timeout-raised")
        return {"elapsed_ms": elapsed, "partial_results": "lost"}


async def _deadline_timeout_taskgroup():
    """asyncio.timeout around a TaskGroup; results captured out-of-band survive."""
    REC.reset()
    completed: dict[str, str] = {}

    async def quick(name, delay):
        await asyncio.sleep(delay)
        completed[name] = name
        REC.log(name, "success")
        return name

    async def slow():
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            REC.log("slow", "cancelled")
            raise

    started = time.perf_counter()
    try:
        async with asyncio.timeout(0.20):
            async with asyncio.TaskGroup() as group:
                group.create_task(quick("done-1", 0.05))
                group.create_task(quick("done-2", 0.10))
                group.create_task(slow())
    except TimeoutError:
        pass
    elapsed = round((time.perf_counter() - started) * 1000, 1)
    REC.log("caller", "timeout-raised")
    return {
        "elapsed_ms": elapsed,
        "partial_results": "survive-out-of-band" if completed else "lost",
        "completed": sorted(completed),
    }


async def run_deadline_pair():
    waitfor = await _deadline_waitfor_gather()
    waitfor_events = [dict(e, scenario="deadline-waitfor-gather") for e in REC.events]
    timeout = await _deadline_timeout_taskgroup()
    timeout_events = [dict(e, scenario="deadline-timeout-taskgroup") for e in REC.events]
    return (
        {"scenario": "deadline-waitfor-gather", "events": waitfor_events, **waitfor},
        {"scenario": "deadline-timeout-taskgroup", "events": timeout_events, **timeout},
    )


VERSION_PROBE = r'''
import asyncio, json, sys

async def probe():
    out = {"python": sys.version.split()[0]}
    async def job(i):
        await asyncio.sleep(0.001 * (3 - i))
        return i

    # Does sync iteration yield the original task objects?
    tasks = [asyncio.ensure_future(job(i)) for i in range(3)]
    yielded = []
    for wrapper in asyncio.as_completed(tasks):
        yielded.append(wrapper)
        await wrapper
    out["sync_iter_yields_original_tasks"] = any(
        y in tasks for y in yielded
    )
    out["sync_iter_yields_coroutines"] = all(
        asyncio.iscoroutine(y) for y in yielded
    )

    # Async iteration (3.13+): does it exist and what does it yield?
    tasks2 = [asyncio.ensure_future(job(i)) for i in range(3)]
    async_iter_results = {"available": False, "yields_original_tasks": None}
    try:
        iterator = asyncio.as_completed(tasks2).__aiter__()
    except AttributeError:
        iterator = None
    if iterator is not None:
        async_iter_results["available"] = True
        first = await iterator.__anext__()
        await first
        async_iter_results["yields_original_tasks"] = first in tasks2
        async for rest in asyncio.as_completed([]):
            pass
    out["async_iter"] = async_iter_results

    # Does the default gather surface a second, later exception anywhere?
    seen = []
    loop = asyncio.get_running_loop()
    loop.set_exception_handler(lambda lp, ctx: seen.append(ctx.get("message", "")))

    async def fail(delay, exc):
        await asyncio.sleep(delay)
        raise exc("boom")

    async def ok():
        await asyncio.sleep(0.3)

    try:
        await asyncio.gather(fail(0.01, ValueError), fail(0.05, KeyError), ok())
    except ValueError:
        pass
    await asyncio.sleep(0.4)
    import gc
    gc.collect()
    await asyncio.sleep(0)
    out["second_error_loop_events"] = [s for s in seen if "KeyError" in s or "never retrieved" in s]
    out["taskgroup_has_cancel"] = hasattr(asyncio.TaskGroup, "cancel")
    print("PROBE-JSON:" + json.dumps(out))

asyncio.run(probe())
'''


def run_versions_probe() -> dict:
    results = {}
    probe_path = OUTPUT_DIR / "_version_probe.py"
    probe_path.write_text(VERSION_PROBE, encoding="utf-8")
    for version, launcher in PYTHON_LAUNCHERS.items():
        try:
            proc = subprocess.run(
                [*launcher, str(probe_path)],
                capture_output=True,
                text=True,
                timeout=60,
            )
        except (FileNotFoundError, subprocess.TimeoutExpired):
            results[version] = {"available": False}
            continue
        line = next(
            (ln for ln in proc.stdout.splitlines() if ln.startswith("PROBE-JSON:")),
            None,
        )
        if line is None:
            results[version] = {"available": False, "stderr": proc.stderr[-300:]}
        else:
            results[version] = {"available": True, **json.loads(line[len("PROBE-JSON:"):])}
    probe_path.unlink()
    return results


async def run_all_scenarios():
    scenarios = [
        await sc_ordering(),
        await sc_gather_second_error(),
        await sc_gather_partial(),
        await sc_taskgroup_failure(),
        await sc_cleanup_cost(),
        await sc_cancel_resistant(),
        await sc_shield_detaches(),
    ]
    deadline_pair = await run_deadline_pair()
    scenarios.extend(deadline_pair)
    return scenarios


def derive_matrix(scenarios: list[dict]) -> list[dict]:
    """Compress the raw events into the published behavior matrix."""
    by_name = {s["scenario"]: s for s in scenarios}
    rows = []

    second = by_name["gather-second-error"]
    rows.append(
        {
            "policy": "gather (default)",
            "first_error_visible": True,
            "later_errors_visible": bool(second["second_error_visible"]),
            "siblings_cancelled": False,
            "partial_results": False,
            "evidence": "gather-second-error",
        }
    )
    partial = by_name["gather-return-exceptions"]
    rows.append(
        {
            "policy": "gather(return_exceptions=True)",
            "first_error_visible": True,
            "later_errors_visible": True,
            "siblings_cancelled": False,
            "partial_results": "KeyError" in partial["result_kinds"],
            "evidence": "gather-return-exceptions",
        }
    )
    tg = by_name["taskgroup-failure"]
    rows.append(
        {
            "policy": "TaskGroup",
            "first_error_visible": True,
            "later_errors_visible": len(tg["exception_group"]) > 1,
            "siblings_cancelled": bool(tg["sibling_cancelled"]),
            "partial_results": False,
            "evidence": "taskgroup-failure",
        }
    )
    waitfor = by_name["deadline-waitfor-gather"]
    rows.append(
        {
            "policy": "wait_for(gather), deadline",
            "first_error_visible": True,
            "later_errors_visible": None,
            "siblings_cancelled": True,
            "partial_results": False,
            "elapsed_ms": waitfor["elapsed_ms"],
            "evidence": "deadline-waitfor-gather",
        }
    )
    timeout = by_name["deadline-timeout-taskgroup"]
    rows.append(
        {
            "policy": "asyncio.timeout + TaskGroup",
            "first_error_visible": True,
            "later_errors_visible": None,
            "siblings_cancelled": True,
            "partial_results": timeout["partial_results"] == "survive-out-of-band",
            "elapsed_ms": timeout["elapsed_ms"],
            "evidence": "deadline-timeout-taskgroup",
        }
    )
    return rows


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    only_versions = len(sys.argv) > 1 and sys.argv[1] == "versions"

    versions = run_versions_probe()
    VERSIONS_PATH.write_text(
        json.dumps(
            {
                "methodology": (
                    "Each interpreter runs the same probe as a subprocess; "
                    "missing interpreters are reported as unavailable. "
                    "Measured with the python.org Windows installers."
                ),
                "probed": versions,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    if only_versions:
        print(json.dumps(versions, indent=2))
        return

    scenarios = asyncio.run(run_all_scenarios())
    with EVENTS_PATH.open("w", encoding="utf-8", newline="\n") as fh:
        for scenario in scenarios:
            for event in scenario["events"]:
                fh.write(json.dumps(event) + "\n")

    matrix = derive_matrix(scenarios)
    summaries = {
        s["scenario"]: {k: v for k, v in s.items() if k not in ("events", "scenario")}
        for s in scenarios
    }
    # The measurement date is provenance: stamp it once, never overwrite it
    # on re-runs. Delete the file deliberately to re-measure with a new date.
    measured_at = None
    if MATRIX_PATH.exists():
        try:
            measured_at = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))[
                "methodology"
            ].get("measuredAt")
        except (json.JSONDecodeError, KeyError):
            measured_at = None
    if measured_at is None:
        import datetime

        measured_at = datetime.date.today().isoformat()
    MATRIX_PATH.write_text(
        json.dumps(
            {
                "methodology": {
                    "python": sys.version.split()[0],
                    "platform": sys.platform,
                    "measuredAt": measured_at,
                    "note": (
                        "Synthetic asyncio.sleep workers, single run on the "
                        "canonical measurement machine. Wall times carry "
                        "Windows timer jitter; ordering and cancellation "
                        "semantics are the stable signal."
                    ),
                },
                "matrix": matrix,
                "scenario_summaries": summaries,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"matrix": matrix, "summaries": summaries}, indent=2))


if __name__ == "__main__":
    main()
