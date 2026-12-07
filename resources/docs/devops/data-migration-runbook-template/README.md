# Data Migration Runbook — Companion Resources

Companion files for the [Data Migration Runbook Template](https://stackpractices.com/docs/data-migration-runbook-template/) on StackPractices.com.

## What's included

| File | Format | Description |
|------|--------|-------------|
| `migration-runbook.md` | Markdown | Blank runbook: header with owners and rollback deadline, baseline capture, dry-run gate, execution table, validation, rollback |
| `example-filled.md` | Markdown | The same runbook filled end to end for a realistic 80 GB PostgreSQL 14 → 16 migration, with estimates, actuals, and evidence |
| `validate-migration.sh` | Bash | Row-count comparison between source and target PostgreSQL databases, table by table |
| `bench-dump-restore.sh` | Bash + Docker | Reproducible benchmark: measures `pg_dump`/`pg_restore` timing at three scales with restore parallelism 1/2/4/8 |
| `corruption-lab.sh` | Bash + Docker | Validation-layer experiment: injects six controlled corruptions (truncation, mojibake, tz shift, precision loss, NULLs, deleted rows) and measures which validation layer catches which — writes `results/corruption-matrix.json` |
| `bench-results.csv` | CSV | The measurements behind the timings published on StackPractices, with hardware and methodology notes below |

## Quick start

### 1. Copy the runbook

```bash
cp migration-runbook.md oncall/migrations/$(date +%Y-%m-%d)-my-migration.md
```

Fill in every `______` blank: hostnames, row counts, thresholds, owners, and the decision record. If you're not sure what a filled runbook looks like, read `example-filled.md` first — it's the same file completed for a realistic scenario.

### 2. Run the validation script

```bash
export DB_NAME=mydb DB_USER=readonly
export TABLES="orders users payments"

./validate-migration.sh \
  --source source.db.internal \
  --target target.db.internal
```

The script prints a per-table comparison and exits non-zero if any count mismatches — wire it into your dry-run and post-migration validation steps.

### 3. Reproduce the benchmark

```bash
bash bench-dump-restore.sh
```

Requires Docker and nothing else: the script spins up a throwaway `postgres:16` container, generates a 4-table dataset at three scales (~0.25 / ~1 / ~3 GiB), times `pg_dump` (custom format serial, directory format `-j1`/`-j4`/`-j8`) and `pg_restore -j1/2/4/8`, writes `bench-results.csv`, and removes the container. Expect 20-30 minutes depending on hardware.

### 4. Reproduce the corruption lab

```bash
bash corruption-lab.sh
```

~2 minutes, Docker only. Builds a 500-row source table (multibyte UTF-8, timestamptz, numerics), copies it with one controlled corruption per variant, and measures detection per validation layer. Output: `results/corruption-matrix.json`. The measured matrix behind the validation section is committed in `results/` — re-run to verify on your own hardware.

## Published measurements (2026-12-07)

Hardware and methodology, so you can judge how they transfer to yours:

- AMD Ryzen 9 9950X3D (16C/32T), 62 GB RAM, local NVMe SSD, PostgreSQL 16 in Docker on Windows/WSL2
- Multi-table schema (customers, orders, order_items, payments) with secondary indexes — `pg_restore` parallelizes per table/index, so a single-table test would understate parallel speedup
- Data is moderately compressible operational-like rows; very compressible or binary-heavy data shifts the numbers

| Scale | Size | Dump `-Fc` (serial) | Restore `-j1` | `-j2` | `-j4` | `-j8` |
|---|---|---|---|---|---|---|
| small (2.05M rows) | 0.24 GiB | 8.4 s | 3.6 s | 2.0 s | 1.8 s | 1.8 s |
| medium (8.2M rows) | 0.97 GiB | 34.4 s | 17.1 s | 8.1 s | 7.2 s | 7.1 s |
| large (24.6M rows) | 2.91 GiB | 106.3 s | 46.3 s | 25.4 s | 22.8 s | 22.0 s |

Parallel dump on the large dataset (directory format `-Fd`, the only `pg_dump` format supporting `-j`): 73.2 s at `-j1`, 34.1 s at `-j4`, 34.3 s at `-j8` — same saturation story as the restore.

Absolute numbers are hardware-dependent; what transfers is the shape: the serial compressed dump is CPU-bound and slow (~30 MiB/s here), parallel restore saturates early, and compressed dumps shrink ~5x. See the [full analysis on StackPractices](https://stackpractices.com/docs/data-migration-runbook-template/).

## Rehearse before production

1. Run the dry-run section against a staging copy at production scale.
2. Record actual durations in the runbook — they become the baseline for the next estimate.
3. Rehearse the rollback steps at least once before the production window.
