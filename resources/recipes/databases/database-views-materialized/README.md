# Database Views and Materialized Views Lab

Companion code for the StackPractices database views and materialized views recipe.

This is a reproducible Docker lab, not a bag of syntax snippets. It loads the same logical report dataset into PostgreSQL, SQL Server, and MySQL, then measures what changes when the report is a regular view, a PostgreSQL materialized view, a SQL Server indexed view, or a MySQL summary table.

## What the lab covers

- **PostgreSQL 16.16**: regular view, materialized view, blocking vs concurrent refresh, `WITH NO DATA`, invalid unique-index requirements, staleness, object size, and a refresh log table.
- **SQL Server 2022 Developer Edition**: regular view, indexed view with `SCHEMABINDING`, the real `COUNT_BIG(*)` error, read timing with `NOEXPAND`, and write cost before/after creating the indexed view.
- **MySQL 8.4**: regular view, summary table, rebuild plus atomic `RENAME TABLE` swap, reader behavior during the swap, staleness, and trigger write amplification for a simpler additive aggregate.

MariaDB is discussed in the recipe because it has the same no-native-materialized-view operational shape, but the measured container is MySQL 8.4.

## Requirements

- Docker with Docker Compose
- Python 3.12+
- Python packages from `requirements.txt`

```bash
python -m pip install -r requirements.txt
```

SQL Server needs enough memory for the official container. The full lab uses three databases at once.

## Run it

```bash
bash scripts/run-lab.sh
```

The script recreates the containers, runs the three experiments, regenerates the evidence dataset and SVGs, and removes the Docker Compose project when it exits. On Windows Git Bash it uses `py -3.12` automatically when available; otherwise it uses `python3`. Set `PYTHON_BIN` to override.

To regenerate the derived files without rerunning the databases and check their required evidence fields:

```bash
python scripts/build-evidence.py
python scripts/test-build-evidence.py
```

## Important output files

- `results/postgres-results.json` — measured PostgreSQL timings, refresh-reader samples, sizes, staleness rows, and requirement errors.
- `results/postgres-errors.txt` — exact PostgreSQL errors for missing/partial/expression unique indexes and an unpopulated materialized view.
- `results/mysql-results.json` — measured MySQL view/summary timings, atomic-swap reader samples, and trigger write cost.
- `results/sqlserver-results.json` — SQL Server timings, write ratio, edition, and the captured `COUNT_BIG(*)` error.
- `results/evidence-matrix.json` — normalized dataset used by the article.
- `results/evidence-matrix.md` — the operational matrix in Markdown.
- `results/dbviews-read-cost*.svg` — regular-view vs materialized/indexed/summary read cost, desktop/mobile and EN/ES.
- `results/dbviews-refresh-timeline*.svg` — PostgreSQL blocking vs concurrent refresh visualization, desktop/mobile and EN/ES.
- `results/dbviews-mysql-swap-timeline*.svg` — reader latency during the MySQL rebuild+atomic swap, desktop/mobile and EN/ES.
- `results/dbviews-write-cost*.svg` — write-path cost ratios and absolute batch times, desktop/mobile and EN/ES.
- `results/dbviews-storage-compression*.svg` — PostgreSQL base-table vs materialized-aggregate storage, desktop/mobile and EN/ES.
- `results/dbviews-operational-matrix*.svg` — operational comparison matrix, desktop/mobile and EN/ES.

## Measured results worth reading twice

These numbers are reproducibility evidence, not universal benchmarks. They come from local Docker containers on 2026-12-07 with 500,000 orders and 1,000,000 order items.

- PostgreSQL regular view: **842ms**; materialized view read: **1.23ms**.
- PostgreSQL blocking refresh: **741ms**, with one concurrent read waiting **737ms**. Concurrent refresh: **690ms**, with max read latency **1.5ms** and no reader errors.
- SQL Server regular view: **145ms**; indexed view read with `NOEXPAND`: **1.66ms**. The 5,000-order/10,000-item write batch was **1.44x** slower after the indexed view existed.
- MySQL regular view: **1,506ms**; summary-table read: **1.35ms**. Rebuild plus atomic swap took **1,211ms**; readers saw zero errors, though the metadata-lock window pushed max read latency to **51ms**.
- MySQL trigger maintenance for a simpler additive aggregate made the 5,000-order insert batch **2.15x** slower.

## File map

- `docker-compose.yml` — PostgreSQL 16, MySQL 8.4, SQL Server 2022 containers.
- `experiments/postgres_lab.py` — PostgreSQL measurement harness.
- `experiments/mysql_lab.py` — MySQL measurement harness.
- `experiments/sqlserver_lab.py` — SQL Server measurement harness.
- `scripts/run-lab.sh` — end-to-end runner.
- `scripts/build-evidence.py` — normalized dataset and SVG generator.
- `scripts/test-build-evidence.py` — regression checks for the generated evidence files.
- `postgresql_views.sql`, `sqlserver_indexed_view.sql`, `mysql_simulated_mv.sql`, `pg_cron_schedule.sql` — short SQL extracts for readers who only need one engine. The measured evidence comes from `experiments/` and `results/`.
