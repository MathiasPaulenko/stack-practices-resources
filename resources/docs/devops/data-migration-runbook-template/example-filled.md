# Data Migration Runbook: pg14-to-16-shopdb

Filled example companion to [Data Migration Runbook Template](https://stackpractices.com/docs/data-migration-runbook-template/). The scenario is realistic but fictional: a PostgreSQL 14 → 16 upgrade, 80 GiB of operational data, moving off self-hosted hardware onto a managed instance, big bang inside a 4-hour maintenance window. Numbers are internally coherent — estimates vs. actuals are the point of the example.

## 0. Header

| Field | Value |
|-------|-------|
| Migration window | 2026-11-14 02:00 → 06:00 UTC |
| Migration owner | @dba-maria — calls go/no-go |
| Backup owner | @dba-sven — acts if maria is unreachable |
| Comms channel | #incident-mig-pg16 + bridge line |
| Go/no-go decision at | 01:50 — after dry-run review on 11-12 |
| Rollback deadline | 05:00 — past this, fix forward; do not roll back |
| Strategy | big bang — 80 GiB fits the window with slack; CDC complexity not justified |

Post to the channel when you start, at the gate, at cutover, when validation
passes, and at close. If it isn't in the channel, it didn't happen.

## 1. Pre-Migration Baseline

### Source System

```bash
pg_dump -h pg14.shop.internal -U mig_readonly shopdb | gzip > /backups/pre-migration.sql.gz
gunzip -t /backups/pre-migration.sql.gz

psql -h pg14.shop.internal -c "SELECT pg_size_pretty(pg_database_size('shopdb'));"
psql -h pg14.shop.internal -c "SELECT COUNT(*) FROM orders;"
psql -h pg14.shop.internal -c "SELECT MAX(updated_at) FROM orders;"
```

| Metric | Value | Notes |
|--------|-------|-------|
| Database size | 81.4 GB | measured 2026-11-12 |
| Table row counts | orders 41.2M, order_items 118.7M, customers 2.9M, payments 38.5M | |
| Latest update timestamp | 2026-11-12 23:41:02 | heartbeat check |
| Active connections | 34 | mostly idle |
| Replication lag | 0.4 s | single read replica |

### Target System

- [x] Target schema created and matches source structure — pg16-staging verified 11-10
- [x] Target indexes built and validated — created post-restore instead, see 4d note
- [x] Target storage capacity > 2x expected data size — 500 GiB provisioned
- [x] Network connectivity verified — 1.1 GB/s throughput tested 11-11
- [x] Target performance baseline established — pgbench baseline in mig-notes.md

### Application

- [x] maintenance-mode flag deployed in v2.14.0
- [x] switch-datastore endpoint tested in staging 11-09
- [x] Dashboards duplicated for pg16 target metrics

## 2. Migration Strategy

**Selected:** big bang — **why:** 81 GB restores inside the window with slack per the 11-12 dry run; dual-write/CDC adds weeks of app work for a one-shot version upgrade we can absorb in a maintenance window.

## 3. Dry Run

Executed 2026-11-12 on pg16-staging from the 11-11 production snapshot copy.

| Dry run result | Value |
|----------------|-------|
| Duration (measured) | restore 52 min, full sequence 127 min — feeds step estimates |
| Rows migrated | 201.3M total across 4 tables |
| Errors encountered | 1 — `lc_collate` mismatch on staging, fixed by recreating cluster with `es_ES` collate for legacy columns |
| Validation passed | [x] after collation fix |

**Decision gate:** PASSED 11-12 18:00 — go confirmed in #incident-mig-pg16.

The collation mismatch is exactly what the dry run exists for: on staging it cost 40 minutes. In production it would have cost the window.

## 4. Production Execution

| # | Step | Owner | Est. | Actual | Evidence |
|---|------|-------|------|--------|----------|
| 4a | Final snapshot | @dba-maria | 15 min | 22 min | snap-20261114-021847 |
| 4b | Freeze writes | @tech-lead-owen | 5 min | 4 min | write-rate graph at 0, 02:24 |
| 4c | Parallel dump `-Fd -j4` | @dba-maria | 25 min | 31 min | dump/manifest.json, 14.2 GiB |
| 4d | Restore `-j4` | @dba-maria | 60 min | 71 min | migration.log |
| 4e | Switch traffic | @tech-lead-owen | 10 min | 7 min | deploy 4f2a91c |

### Step 4a: Final Backup

```bash
aws rds create-db-snapshot \
  --db-instance-identifier shopdb-pg14 \
  --db-snapshot-identifier pre-migration-20261114-0218
```

Snapshot queue was slower than the dry run suggested — 22 min vs 15 est. Slack absorbed it.

### Step 4b: Freeze Writes

```bash
curl -X POST http://app.internal/admin/maintenance-mode
psql -h pg14.shop.internal -c "SELECT COUNT(*) FROM pg_stat_activity WHERE state = 'active';"
```

3 active sessions at freeze time — two cron jobs killed after verifying they were mid-backfill, not mid-order.

### Step 4c/4d: Dump and Restore

```bash
pg_dump -h pg14.shop.internal -U mig_readonly -Fd -j4 -f /mig/dumpdir shopdb
pg_restore -h pg16.managed.example -U postgres -j4 -d shopdb /mig/dumpdir 2>&1 | tee migration.log
```

Serial `-Fc` dump measured in the dry run at ~30 MiB/s would have taken ~45 minutes alone — over half the migration budget. Directory format with `-j4` parallelizes the dump across the four big tables and was the single biggest window saver. Restore ran 11 minutes over the dry-run estimate; the managed instance's network storage is the difference, and it is exactly the kind of thing you only learn by rehearsing on the real target class.

### Step 4e: Switch Traffic

```bash
curl -X POST http://app.internal/admin/target-health-check
curl -X POST http://app.internal/admin/switch-datastore \
  -H "Content-Type: application/json" \
  -d '{"target": "pg16"}'
curl -X POST http://app.internal/admin/normal-mode
```

## 5. Validation

| Check | Source | Target | Match | Evidence |
|-------|--------|--------|-------|----------|
| Total row count | 201,304,118 | 201,304,118 | [x] | counts-20261114.log |
| Per-table counts | see validate output | identical | [x] | validate-migration.sh output |
| Checksum payments | 8,471,002,113,498 | 8,471,002,113,498 | [x] | checksum-payments.log |
| NULL checks | N/A | 0 rows | [x] | null-probes.log |
| Smoke tests | N/A | 34/34 pass | [x] | smoke-report-0441.html |
| Performance within 10% | p95 41 ms | p95 44 ms | [x] | dashboard snapshot 04:50 |

Counts and checksums ran after the write freeze — no moving-target subtraction needed. Validation finished 04:52, inside the window with 68 minutes of slack remaining after all overruns.

## 6. Rollback

Not triggered. The deadline (05:00) was written down before the window. Once the target takes writes you cannot replay backwards, going back stops being free — and validation had to finish inside it, which it did with 8 minutes to spare.

Had it triggered before the deadline:

```bash
curl -X POST http://app.internal/admin/maintenance-mode
curl -X POST http://app.internal/admin/switch-datastore \
  -d '{"target": "shopdb-pg14"}'
curl -X POST http://app.internal/admin/normal-mode
```

Rollback rehearsal on 11-12 took 6 minutes end to end including smoke tests — the source never stopped being intact and read-only.

## 7. After the Migration

- [x] Monitored 48h before standing down — 11-16 04:00, zero migration-related incidents
- [x] Error rates pre/post: 0.21% → 0.19% baseline, no regression
- [x] Target backups verified — first automated snapshot 11-15 03:10
- [x] Actual durations written into this runbook — see column "Actual"
- [ ] Source cleanup scheduled 2026-12-15 (30-day retention) — pg14 stays read-only until then
- [x] Surprise documented: managed-instance restore throughput is roughly half of what local NVMe staging showed; next estimate starts there
- [x] Channel closed 11-16 09:00
