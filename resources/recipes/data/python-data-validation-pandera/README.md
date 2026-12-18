# Pandera DataFrame Validation — Companion Lab

Companion code for the StackPractices recipe [Validate DataFrame Schemas with Pandera](https://stackpractices.com/recipes/python-data-validation-pandera/).

Everything the page shows is generated here: the fixtures, the failure report, the benchmark numbers, and the charts. If a snippet on the page drifts from this repo, the tests fail.

## Layout

- `examples/` — runnable scripts, byte-verbatim with the page snippets:
  - `validate_batch.py` — the schema contract and a first validation in one file
  - `failure_report.py` — lazy validation against the drifted fixture, reading `failure_cases`
  - `pipeline_gate.py` — input/output validation at pipeline boundaries plus a quarantine splitter
  - `polars_validation.py` — the same contract on a Polars frame
  - `hypothesis_check.py` — a real `Hypothesis` two-sample t-test
  - `polars_lazyframe_trap.py` — demonstrates that validating a Polars LazyFrame silently skips data-level checks
- `scripts/` — lab harness:
  - `make_fixtures.py` — regenerates the CSV fixtures
  - `run_benchmarks.py` — measures validation cost (the slow step, a couple of minutes)
  - `make_charts.py` — renders the benchmark SVGs from the measured JSON
  - `run_all.py` — regenerates everything in order (`--no-benchmark` to skip the slow step)
- `fixtures/` — `orders_valid.csv` (passes) and `orders_drifted.csv` (upstream drift on purpose)
- `results/` — versioned evidence: example outputs, `benchmark-results.json`, chart SVGs
- `corpus/` — `import-styles.csv`: point-in-time coding of 14 pandera tutorial/documentation pages (import style, outcome on pandera 0.37, verbatim evidence), backing the page's API-traps section
- `tests/` — pytest suite exercising every example, the schema contract, and the API traps

## Running

```bash
pip install -r requirements.txt
python -m pytest tests/ -v
python scripts/run_all.py --no-benchmark   # regenerate fixtures + outputs
python scripts/run_all.py                  # full pass including the benchmark
```

## What the benchmark measured

Validation cost on valid data, median of 5 timed repetitions after one warm-up, same generated batch for every configuration. Measured 2026-12-18 on Windows 11, Python 3.12.10, pandera 0.37.1, pandas 3.1.2, polars 2.2.0. Raw repetitions in `results/benchmark-results.json`; `measured_at` is stamped once and never overwritten on re-runs, so the provenance of the numbers stays honest.

Median wall time at 1M rows: pandas built-in checks ~24 ms, a vectorized custom check ~26 ms, the same check written element-wise ~260 ms, polars built-in checks ~57 ms. Treat these as shapes, not universal constants — absolute numbers move with hardware and data width.
