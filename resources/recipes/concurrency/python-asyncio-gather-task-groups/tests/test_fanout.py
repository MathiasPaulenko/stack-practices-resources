"""Regression tests for fanout.py.

Written with unittest.IsolatedAsyncioTestCase so they run under both
`python -m pytest` and `python -m unittest` with no plugin dependency.
"""

from __future__ import annotations

import asyncio
import subprocess
import sys
import unittest
from contextlib import aclosing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fanout import (  # noqa: E402
    Err,
    Ok,
    race_first_success,
    run_all_or_nothing,
    run_independent_batch,
    run_progressive,
)

EXAMPLES_DIR = Path(__file__).resolve().parent.parent


async def job(i: int, fail: bool = False, delay: float = 0.01) -> int:
    await asyncio.sleep(delay)
    if fail:
        raise ValueError(f"job {i} failed")
    return i * 10


def orphan_tasks() -> list[asyncio.Task]:
    current = asyncio.current_task()
    return [
        task
        for task in asyncio.all_tasks()
        if task is not current and not task.done()
    ]


class AllOrNothingTests(unittest.IsolatedAsyncioTestCase):
    async def test_results_in_input_order(self):
        async def delayed(i: int, delay: float) -> int:
            await asyncio.sleep(delay)
            return i

        results = await run_all_or_nothing(
            [delayed(0, 0.05), delayed(1, 0.01), delayed(2, 0.03)]
        )
        self.assertEqual(results, [0, 1, 2])

    async def test_failure_cancels_siblings_and_raises_group(self):
        cancelled = asyncio.Event()

        async def slow():
            try:
                await asyncio.sleep(5)
            except asyncio.CancelledError:
                cancelled.set()
                raise

        async def failer():
            await asyncio.sleep(0.01)
            raise KeyError("boom")

        with self.assertRaises(ExceptionGroup) as caught:
            await run_all_or_nothing([slow(), failer()])
        self.assertEqual(
            [type(e) for e in caught.exception.exceptions], [KeyError]
        )
        self.assertTrue(cancelled.is_set())

    async def test_no_orphan_tasks_after_failure(self):
        async def failer():
            raise RuntimeError("early")

        async def slow():
            await asyncio.sleep(5)

        with self.assertRaises(ExceptionGroup):
            await run_all_or_nothing([slow(), failer()])
        self.assertEqual(orphan_tasks(), [])


class IndependentBatchTests(unittest.IsolatedAsyncioTestCase):
    async def test_every_input_gets_a_slot_in_order(self):
        outcomes = await run_independent_batch(
            [job(1), job(2, fail=True), job(3)]
        )
        self.assertEqual(len(outcomes), 3)
        self.assertEqual(outcomes[0], Ok(10))
        self.assertIsInstance(outcomes[1], Err)
        self.assertIsInstance(outcomes[1].error, ValueError)
        self.assertEqual(outcomes[2], Ok(30))

    async def test_siblings_keep_running_after_a_failure(self):
        finished = asyncio.Event()

        async def slow():
            await asyncio.sleep(0.05)
            finished.set()
            return "done"

        outcomes = await run_independent_batch([slow(), job(1, fail=True)])
        self.assertTrue(finished.is_set())
        self.assertEqual(outcomes[0], Ok("done"))

    async def test_empty_input(self):
        self.assertEqual(await run_independent_batch([]), [])


class ProgressiveTests(unittest.IsolatedAsyncioTestCase):
    async def test_completion_order_and_keys(self):
        jobs = {
            "slow": job(1, delay=0.05),
            "fast": job(2, delay=0.01),
            "mid": job(3, delay=0.03),
        }
        seen = []
        async for key, outcome in run_progressive(jobs):
            seen.append((key, outcome))
        self.assertEqual([key for key, _ in seen], ["fast", "mid", "slow"])
        self.assertTrue(all(isinstance(outcome, Ok) for _, outcome in seen))

    async def test_failures_arrive_as_err_values(self):
        jobs = {"bad": job(1, fail=True), "good": job(2)}
        outcomes = {}
        async for key, outcome in run_progressive(jobs):
            outcomes[key] = outcome
        self.assertIsInstance(outcomes["bad"], Err)
        self.assertEqual(outcomes["good"], Ok(20))

    async def test_early_break_cancels_remaining(self):
        started = asyncio.Event()

        async def slow():
            started.set()
            await asyncio.sleep(5)
            return "never"

        jobs = {"slow": slow(), "fast": job(1, delay=0.01)}
        async with aclosing(run_progressive(jobs)) as stream:
            async for key, _ in stream:
                if key == "fast":
                    break
        await asyncio.sleep(0)
        self.assertEqual(orphan_tasks(), [])

    async def test_no_orphans_after_full_consumption(self):
        jobs = {str(i): job(i, delay=0.01) for i in range(5)}
        async for _ in run_progressive(jobs):
            pass
        self.assertEqual(orphan_tasks(), [])


class RaceFirstSuccessTests(unittest.IsolatedAsyncioTestCase):
    async def test_fast_failure_does_not_end_the_race(self):
        async def failer():
            await asyncio.sleep(0.01)
            raise KeyError("mirror down")

        async def winner():
            await asyncio.sleep(0.03)
            return "payload"

        result = await race_first_success([failer(), winner()])
        self.assertEqual(result, "payload")

    async def test_losers_are_cancelled_and_awaited(self):
        loser_cancelled = asyncio.Event()

        async def loser():
            try:
                await asyncio.sleep(5)
            except asyncio.CancelledError:
                loser_cancelled.set()
                raise

        async def winner():
            await asyncio.sleep(0.01)
            return 42

        result = await race_first_success([loser(), winner()])
        self.assertEqual(result, 42)
        self.assertTrue(loser_cancelled.is_set())
        self.assertEqual(orphan_tasks(), [])

    async def test_all_fail_raises_group_with_every_error(self):
        async def failer(i: int):
            await asyncio.sleep(0.01)
            raise ValueError(f"failure {i}")

        with self.assertRaises(ExceptionGroup) as caught:
            await race_first_success([failer(1), failer(2), failer(3)])
        self.assertEqual(len(caught.exception.exceptions), 3)

    async def test_empty_race_is_rejected(self):
        with self.assertRaises(ValueError):
            await race_first_success([])


class DocumentedSemanticsTests(unittest.IsolatedAsyncioTestCase):
    """Lock in the runtime behavior the recipe documents, so a future
    Python that changes it fails loudly here instead of in the page."""

    async def test_default_gather_erases_the_second_error(self):
        loop = asyncio.get_running_loop()
        surfaced: list[str] = []
        previous = loop.get_exception_handler()
        loop.set_exception_handler(
            lambda lp, ctx: surfaced.append(ctx.get("message", ""))
        )
        try:
            async def fail(delay: float, exc: type[Exception]):
                await asyncio.sleep(delay)
                raise exc("boom")

            async def ok():
                await asyncio.sleep(0.1)

            with self.assertRaises(ValueError):
                await asyncio.gather(
                    fail(0.01, ValueError), fail(0.03, KeyError), ok()
                )
            await asyncio.sleep(0.15)
            import gc

            gc.collect()
            await asyncio.sleep(0)
        finally:
            loop.set_exception_handler(previous)
        self.assertEqual(surfaced, [])


class ExampleScriptsTests(unittest.TestCase):
    """Every example published in the recipe must run end to end."""

    def test_examples_run_clean(self):
        scripts = sorted(EXAMPLES_DIR.glob("example_*.py"))
        self.assertGreaterEqual(len(scripts), 4, "example scripts missing")
        for script in scripts:
            with self.subTest(script=script.name):
                proc = subprocess.run(
                    [sys.executable, str(script)],
                    capture_output=True,
                    text=True,
                    timeout=60,
                    cwd=script.parent,
                )
                self.assertEqual(
                    proc.returncode,
                    0,
                    f"{script.name} failed:\n{proc.stdout}\n{proc.stderr}",
                )
                self.assertNotIn("never retrieved", proc.stderr)
                self.assertNotIn("Traceback", proc.stderr)


if __name__ == "__main__":
    unittest.main()
