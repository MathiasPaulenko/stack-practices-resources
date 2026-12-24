# SQL Window Functions for Ranking and Running Totals

Reproducible SQL lab for the StackPractices recipe
[SQL Window Functions for Ranking and Running Totals](https://stackpractices.com/recipes/sql-window-functions-ranking/).

The lab verifies the nine semantic queries against PostgreSQL 16.16, MySQL 8.4.13, and SQLite 3.53.4. It also records two PostgreSQL performance experiments: a selective top-10 leaderboard query over 100,000 generated rows before and after a composite index, and a scaling benchmark that repeats the measurement at four table sizes.

## Layout

| Path | Purpose |
| --- | --- |
| `queries/` | Ten SQL artifacts copied verbatim into the recipe |
| `sql/postgres/` | PostgreSQL fixture setup |
| `sql/mysql/` | MySQL fixture setup |
| `sql/sqlite/` | SQLite fixture setup |
| `expected/` | Expected rows for the nine semantic queries |
| `harness/run_lab.py` | Docker/sqlite runner, assertions, dialect probes, and performance probe |
| `harness/run_scaling.py` | Scaling benchmark: same query measured at 10k/100k/500k/1M rows, both variants |
| `harness/generate_visuals.py` | Regenerates the recipe SVGs (frame coverage, LAG timeline, scaling chart) from fixture data and `results/scaling/scaling.json` |
| `results/` | Raw outputs, canonical CSVs, dialect matrix, run manifest, and `EXPLAIN` receipts |

## Run it

Requirements: Docker and Python 3.11+ with only the standard library. The harness starts disposable containers itself.

```bash
python harness/run_lab.py
```

A successful run ends with a message like:

```text
verified 9 queries across postgres, mysql and sqlite
performance median ms: no-index=6.818, indexed=0.127
```

The exact timings vary by machine. The checked-in receipts are the run used by the recipe: `results/run-manifest.json` and `results/performance/summary.json`.

## What is checked

- `ROW_NUMBER`, `RANK`, and `DENSE_RANK` on deliberate ties.
- Exactly-N versus tied-level top-N queries.
- Default `RANGE` peer behavior versus explicit `ROWS` frames.
- A moving average over rows, with duplicate dates in the input.
- `LAG(revenue, 12)` on an incomplete monthly series and the same calculation over a calendar spine.
- `LAST_VALUE` with the default frame versus a full frame.
- Portable explicit NULL ordering.
- `NULLS LAST`, named `WINDOW` clauses, and default descending NULL ordering probes.
- PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)` for the selective top-10 query, five runs with and without the composite index.
- Scaling benchmark (`python harness/run_scaling.py`): median of 5 runs after 2 warmups at 10k, 100k, 500k, and 1M rows per variant; receipts in `results/scaling/`.

The harness fails if any engine output differs from the JSON files in `expected/`.
