# asyncio Fan-Out Policies Lab

Companion evidence for the StackPractices recipe
[Concurrent Async Tasks with asyncio.gather and Task Groups](https://stackpractices.com/recipes/python-asyncio-gather-task-groups/).

Two halves:

1. **The artifact** — `fanout.py`, four copy-paste fan-out policies
   (`run_all_or_nothing`, `run_independent_batch`, `run_progressive`,
   `race_first_success`) with no dependencies outside the stdlib. Python 3.11+.
2. **The evidence** — `fanout_lab.py`, an instrumented harness that measures
   what the runtime actually does when a child fails: second-error erasure in
   default `gather`, sibling cancellation and cleanup timing in `TaskGroup`,
   deadline behavior, and the `as_completed` identity trap probed as a
   subprocess matrix across Python 3.12, 3.13, 3.14 and 3.15.

## Quickstart

```bash
pip install -r requirements.txt
python run_all.py
```

`run_all.py` executes the lab (writes `outputs/failure-cancellation.jsonl`,
`outputs/fanout-matrix.json` and `outputs/versions.json`), regenerates the
timeline SVGs into `outputs/charts/`, and runs the test suite. The whole run
takes a few seconds; there is no network access — every task is a synthetic
`asyncio.sleep` worker.

## Layout

- `fanout.py` — the four policies, byte-verbatim with the recipe page.
- `example_*.py` — runnable usage examples, one per policy, plus the orphan
  check. The test suite executes every one of them end to end.
- `fanout_lab.py` — measurement scenarios. Events are timestamped with
  `time.perf_counter` and written as JSONL.
- `tests/test_fanout.py` — regression tests, written as
  `unittest.IsolatedAsyncioTestCase` so they run under both pytest and
  unittest with no asyncio plugin.
- `make_charts.py` — renders the failure/cancellation timeline SVGs (EN/ES,
  desktop/mobile) from the measured events.
- `outputs/` — measured artifacts. `fanout-matrix.json` carries the
  methodology (interpreter, platform, measurement date); the date is stamped
  once and never overwritten on re-runs — delete the file to re-measure.

## Cross-version probe

`python fanout_lab.py versions` runs only the interpreter matrix. Each
launcher (`py -3.12` … `py -3.15`) executes the same probe as a subprocess;
missing interpreters are reported as unavailable, never fabricated. The probe
measures three things per version: whether sync iteration of `as_completed`
yields the original tasks, whether the async iterator exists and what it
yields, and whether a second exception in default `gather` surfaces anywhere
(it does not, in any probed version).

## Environment notes

The canonical measurements were taken on Windows 11 with the python.org
installers; wall times carry Windows timer jitter (±15 ms granularity is
visible in the raw events). The ordering and cancellation semantics are the
stable signal — treat exact millisecond values as one measured run, not a
specification.
