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

- `results/benchmark.json` — PostgreSQL 16 index/no-index measurements at 1k, 10k, and 100k rows. Each timing is the median `Execution Time` from seven `EXPLAIN (ANALYZE)` runs after two warmups.
- `results/engine-matrix.json` — executed versus docs-only dialect support.
- `results/sql-cte-index-benchmark*.svg` — desktop and mobile charts in English and Spanish.

The benchmark is a local container comparison. It is useful for understanding the shape of the problem, not as a production SLA.

## Files

| Path | Description |
| --- | --- |
| `setup_test_data.sql` | Portable logical fixture using plain `INT`, `VARCHAR`, and `DECIMAL` types |
| `queries/` | Canonical SQL files executed by the harness |
| `run_harness.py` | Multi-engine correctness harness and expected outputs |
| `run_benchmark.py` | PostgreSQL index/no-index benchmark |
| `generate_engine_matrix.py` | Builds `results/engine-matrix.json` |
| `generate_visuals.py` | Generates the SVG benchmark charts |
| `docker-compose.yml` | PostgreSQL 16, MySQL 8.4, and SQL Server 2022 test containers |
| `requirements.txt` | Python database drivers |
| `01_*.sql` through `13_*.sql` | Interactive examples kept for browsing; the harness-validated source of truth is `queries/` |

Snowflake appears in the matrix as `docs-only`: its recursive `WITH` and `CONNECT BY` syntax is documented, but this harness does not claim to have executed it.

## License

MIT — see the main repository for details.
