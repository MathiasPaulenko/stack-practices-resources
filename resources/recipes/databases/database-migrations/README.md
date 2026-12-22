# Database Migration Tools — Companion Lab

Measured companion for the [Database Migration Tools](https://stackpractices.com/recipes/database-migrations/) recipe.

The lab compares Flyway 13.14.0, Alembic 1.14.0, Liquibase 5.0.5, and Sequelize 6.37.5 against PostgreSQL 16.6. Everything runs in disposable Docker Compose containers; the database data directory is tmpfs and the schema is reset between scenarios.

## Run the lab

Requirements: Docker with Docker Compose and Python 3.10+ on the host. The host script uses only the standard library.

```bash
docker compose up -d --wait postgres
python harness/run_lab.py
docker compose down -v
```

`run_lab.py` copies the canonical examples into `.work/`, mutates that disposable copy for each probe, runs the runners in Docker, and writes the measured artifacts under `results/` and `assets/`. The race scenarios intentionally execute `pg_sleep(4)`, so a full run takes several minutes.

Do not point the compose file at a database you care about. The harness intentionally drops the `public` schema and runs failing migrations.

## What is measured

| Scenario | Receipt pattern |
| --- | --- |
| Clean apply of the same two-step schema change | `results/receipts/clean-*.txt` |
| Editing an already-applied migration | `results/receipts/checksum-*.txt` |
| Failure atomicity when the second statement fails | `results/receipts/atomic-*.txt` |
| `CREATE INDEX CONCURRENTLY` inside or outside runner transactions | `results/receipts/concurrent-index-*.txt` |
| Adopting the runner on a pre-existing database | `results/receipts/adopt-*.txt` |
| Native rollback / downgrade / undo behavior | `results/receipts/rollback-*.txt` |
| Liquibase rollback target semantics: label vs tag | `results/receipts/liquibase-label-not-tag.txt` |
| Alembic autogenerate output for a column rename | `results/receipts/alembic-autogenerate-rename.txt` |
| Two migration runners deploying concurrently | `results/receipts/race-*.txt` |

The condensed outputs are:

- `results/matrix.json` / `results/matrix.csv` — machine-readable behavior matrix.
- `results/race-events.csv` — measured start/exit events for the concurrent deployment timeline.
- `results/liquibase-bootstrap-race.csv` — five synchronized cold-start trials for Liquibase metadata initialization.
- `results/alembic-autogenerate-rename.py` — exact migration emitted by Alembic autogenerate in the measured run.
- `assets/migration-runner-matrix*.svg` — localized desktop/mobile renderings of the matrix.
- `assets/migration-race-timeline*.svg` — localized desktop/mobile renderings of the measured concurrent-runner intervals.

Race timing is intentionally nondeterministic. Reruns can produce different durations and a different Liquibase cold-bootstrap collision count; treat those values as measurements of the recorded run, not as fixed probabilities. The categorical distinctions are the durable evidence: who waits on a lock, who executes the migration body twice, and who fails while writing metadata.

## Canonical examples

`examples/` contains the unmodified two-step migration used as input for every runner:

- Flyway SQL migrations
- Alembic Python revisions
- Liquibase XML changelog
- Sequelize JavaScript migrations

The page inline examples are copied from these files. The harness never edits `examples/`; probes mutate only `.work/`.

## Files

| Path | Purpose |
| --- | --- |
| `docker-compose.yml` | PostgreSQL 16.6 plus the four migration-runner services |
| `examples/` | Canonical migrations for each runner |
| `harness/run_lab.py` | Executes all scenarios and writes receipts, CSV/JSON data, and SVG assets |
| `harness/render_matrix_svg.py` | Renders the measured behavior matrix in English and Spanish |
| `harness/render_race_timeline.py` | Renders the measured race timeline in English and Spanish |
| `runners/` | Dockerfiles and pinned package versions for Alembic, Liquibase, and Sequelize |
| `results/` | Versioned measured outputs cited by the recipe |
| `assets/` | SVG visualizations generated from `results/` |
