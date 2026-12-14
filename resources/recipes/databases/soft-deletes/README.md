# Soft Deletes Companion

Executable companion for the soft delete recipe. It verifies what SQLAlchemy, Sequelize, and Hibernate emit on PostgreSQL, how unique constraints behave across PostgreSQL, MySQL, and SQLite, and how restore and purge flows behave with real rows.

## Run the verified lab

```bash
python verify_soft_deletes.py
```

The script resets only the disposable compose services in this directory, builds the three ORM harnesses, reruns the experiments, renders the compact evidence tables, and validates the expected outputs. Use `--keep-up` if you want to inspect the databases afterwards.

Generated evidence lives in `results/`. The most useful files are:

- `orm-comparison.md` — behavior matrix across the three ORMs.
- `orm-sql-excerpts.md` — representative SQL captured from each harness.
- `unique-constraints.md` — constraint matrix by database engine.
- `restore-output.txt` — cascade restore and conflict output.
- `purge-output.txt` — batch purge output.

## Terminal captures

`results/captures/` holds the terminal videos embedded in the recipe page. They are programmed, not recorded by hand: each one comes from a vhs tape in `scripts/` that executes the real lab commands. Regenerate them with the compose services running:

```bash
vhs scripts/unique-constraints-live.tape
vhs scripts/restore-purge-live.tape
```

The captures are regeneration runs: constraint error messages are deterministic, but timestamps and the restore event id are generated per run and will differ from the canonical outputs in `results/`. Restore those files with `git checkout -- results/` after recapturing if you only wanted the videos.

## Main files

| Path | Description |
|------|-------------|
| `python/soft_delete_sqlalchemy.py` | SQLAlchemy 2.x harness using `with_loader_criteria` and an include-deleted escape hatch |
| `javascript/soft_delete_sequelize.js` | Sequelize paranoid harness with `paranoid: false` and force-delete paths |
| `java/src/main/java/com/stackpractices/softdeletes/` | Hibernate `@SoftDelete` harness with User/Post entities and SQL capture |
| `python/purge_job.py` | Batched tombstone purge used by the restore/purge probe |
| `experiments/unique_constraints.py` | PostgreSQL/MySQL/SQLite unique-constraint behavior experiment |
| `experiments/restore_purge.py` | Restore conflict, tree restore, and batch purge probes |
| `render_evidence.py` | Renders `results/orm-comparison.*` and SQL excerpts from raw JSON outputs |
| `verify_soft_deletes.py` | End-to-end reproducibility check for the full lab |
| `sql/schema_postgres.sql` | PostgreSQL schema with partial unique indexes |
| `sql/schema_mysql.sql` | MySQL schema using a generated active-email key |
| `sql/restore_functions.sql` | Restore helpers used by the restore/purge probes |
| `scripts/*.tape` | vhs tapes that regenerate the terminal captures in `results/captures/` |
| `results/` | Outputs from the last verified run |

The ORM files are intentionally executable harnesses rather than fragments that only look plausible in an article. The implementation pieces are at the top of each file; the assertions and SQL capture are what make the outputs reproducible.
