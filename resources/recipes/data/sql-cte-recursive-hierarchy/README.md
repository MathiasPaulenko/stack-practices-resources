# Recursive CTEs for Hierarchical Data Queries — Companion Resources

Companion code for [Recursive CTEs for Hierarchical Data Queries](https://stackpractices.com/recipes/sql-cte-recursive-hierarchy/).

This repository is a small verification lab, not just a bag of SQL snippets. The same logical fixture is loaded into PostgreSQL, MySQL, SQLite, and SQL Server; `run_harness.py` then compares exact outputs for tree traversal, org charts, aggregation, rollups, BOM explosion, ordering, and cycle detection.

## Quick start

Requirements: Docker with Compose, Python 3.10+, and pip.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

docker compose up -d --wait
python run_harness.py
```

Expected final line:

```text
recursive CTE harness: 43/43 checks passed
```

The harness writes `results/harness-results.json` with engine versions, the command, methodology, and every actual row it compared.

## Benchmark

```bash
python run_benchmark.py
python generate_visuals.py
python generate_engine_matrix.py
```

This produces:

- `results/benchmark.json` — PostgreSQL 16 index/no-index measurements at 1k, 10k, and 100k rows. Each timing is the median `Execution Time` from seven `EXPLAIN (ANALYZE)` runs after two warmups, and each measurement embeds the full captured query plan that produced it.
- `results/engine-matrix.json` — executed versus docs-only dialect support.
- `results/sql-cte-index-benchmark*.svg` — desktop and mobile charts in English and Spanish.

The benchmark is a local container comparison. It is useful for understanding the shape of the problem, not as a production SLA.

## Runaway recursion experiment

```bash
python run_runaway.py
```

Loads the dirty cyclic fixture (1 -> 12 -> 3 -> 2 -> 1) into every engine and runs the traversal with no depth predicate and no cycle guard. Writes `results/runaway.json` with what each engine actually does: MySQL and SQL Server abort on their default recursion caps in milliseconds, PostgreSQL only stops at `statement_timeout`, and SQLite has no engine-side stop at all. Elapsed times are single-run wall times; the outcomes and verbatim error texts are the durable facts.

## BOM diagram

```bash
python generate_bom_diagram.py
```

Generates `sql-cte-bom-dag.d2` / `sql-cte-bom-dag.es.d2` from `BOM_ROWS` in `run_harness.py` and renders them with the d2 CLI to `results/sql-cte-bom-dag*.svg`. The converging arrows into PART-X are the structural reason aggregation has to happen after the explosion. Requires the d2 binary on PATH or at the default Windows install location.

## Files

| Path | Description |
| --- | --- |
| `setup_test_data.sql` | Portable logical fixture using plain `INT`, `VARCHAR`, and `DECIMAL` types |
| `queries/` | Canonical SQL files executed by the harness |
| `run_harness.py` | Multi-engine correctness harness and expected outputs |
| `run_benchmark.py` | PostgreSQL index/no-index benchmark with captured plans |
| `run_runaway.py` | Unguarded-recursion experiment across the four engines |
| `generate_bom_diagram.py` | Generates the BOM DAG diagram sources and renders them with d2 |
| `generate_engine_matrix.py` | Builds `results/engine-matrix.json` |
| `generate_visuals.py` | Generates the SVG benchmark charts |
| `docker-compose.yml` | PostgreSQL 16, MySQL 8.4, and SQL Server 2022 test containers |
| `requirements.txt` | Python database drivers |
| `01_*.sql` through `13_*.sql` | Interactive examples kept for browsing; the harness-validated source of truth is `queries/` |

Snowflake appears in the matrix as `docs-only`: its recursive `WITH` and `CONNECT BY` syntax is documented, but this harness does not claim to have executed it.

## License

MIT — see the main repository for details.
