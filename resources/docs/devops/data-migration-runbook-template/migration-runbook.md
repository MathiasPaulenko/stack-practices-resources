# Data Migration Runbook: `<migration-name>`

Companion to [Data Migration Runbook Template](https://stackpractices.com/docs/data-migration-runbook-template/) on StackPractices.com. Copy this file, fill in every `______` blank, and rehearse before the production run. See `example-filled.md` for what a completed runbook looks like.

## 0. Header

| Field | Value |
|-------|-------|
| Migration window | `<start>` → `<end>` `<timezone>` |
| Migration owner | `<name>` — calls go/no-go |
| Backup owner | `<name>` — acts if the owner is unreachable |
| Comms channel | `<#channel or bridge>` |
| Go/no-go decision at | `<time>` — after the dry-run review |
| Rollback deadline | `<time>` — past this, fix forward; do not roll back |
| Strategy | `<big bang / batch / dual-write / CDC>` — `<one-line why>` |

Post to the channel when you start, at the gate, at cutover, when validation
passes, and at close. If it isn't in the channel, it didn't happen.

## 1. Pre-Migration Baseline

### Source System

```bash
pg_dump -h source.db.internal -U admin mydb | gzip > /backups/pre-migration.sql.gz
gunzip -t /backups/pre-migration.sql.gz

## Record baseline metrics
psql -h source.db.internal -c "SELECT pg_size_pretty(pg_database_size('mydb'));"
psql -h source.db.internal -c "SELECT COUNT(*) FROM orders;"
psql -h source.db.internal -c "SELECT MAX(updated_at) FROM orders;"
```

| Metric | Value | Notes |
|--------|-------|-------|
| Database size | ______ | |
| Table row counts | ______ | |
| Latest update timestamp | ______ | |
| Active connections | ______ | |
| Replication lag | ______ | |

### Target System

- [ ] Target schema created and matches source structure
- [ ] Target indexes built and validated
- [ ] Target storage capacity > 2x expected data size
- [ ] Network connectivity verified between source and target
- [ ] Target performance baseline established

### Application

- [ ] Feature flags configured for dual-write or read-after-write
- [ ] Application code deployed that supports both old and new systems
- [ ] Monitoring dashboards updated with target system metrics

## 2. Migration Strategy

| Strategy | Downtime | Complexity | Use case |
|----------|----------|------------|----------|
| Big bang | Minutes to hours | Low | Small datasets (< 100 GB), simple schema |
| Incremental / batch | Near-zero | Medium | Large datasets, tolerates eventual consistency |
| Dual write | Zero | High | Live systems requiring 100% availability |
| CDC | Near-zero | High | Continuous replication, minimal downtime |

**Selected:** ______ — **why:** ______

## 3. Dry Run

Run against a copy of production data at production scale. Never connected
to production.

```bash
cp /backups/pre-migration.sql.gz /tmp/dry-run.sql.gz
gunzip /tmp/dry-run.sql.gz
psql -h target-staging.db.internal -f /tmp/dry-run.sql

./validate-migration.sh \
  --source source-staging.db.internal \
  --target target-staging.db.internal
```

| Dry run result | Value |
|----------------|-------|
| Duration (measured) | ______ — feeds the step estimates below |
| Rows migrated | ______ |
| Errors encountered | ______ |
| Validation passed | [ ] |

**Decision gate:** if the dry run didn't finish clean at production scale,
the production run does not start. Reschedule or change strategy.

## 4. Production Execution

| # | Step | Owner | Est. | Actual | Evidence |
|---|------|-------|------|--------|----------|
| 4a | Final snapshot | ______ | ______ | ______ | snapshot id |
| 4b | Freeze writes | ______ | ______ | ______ | write-rate metric at 0 |
| 4c | Run migration | ______ | ______ | ______ | migration.log |
| 4d | Switch traffic | ______ | ______ | ______ | config change id |

### Step 4a: Final Backup

```bash
aws rds create-db-snapshot \
  --db-instance-identifier source-db \
  --db-snapshot-identifier pre-migration-$(date +%Y%m%d-%H%M%S)
```

### Step 4b: Freeze Writes (big bang only)

```bash
curl -X POST http://app.internal/admin/maintenance-mode

## Verify no active writes
psql -h source.db.internal -c "SELECT COUNT(*) FROM pg_stat_activity WHERE state = 'active';"
```

### Step 4c: Execute Migration

```bash
MIGRATION_START=$(date -u +%Y-%m-%dT%H:%M:%SZ)
echo "Migration started: $MIGRATION_START"

psql -h target.db.internal -f migration-script.sql 2>&1 | tee migration.log

MIGRATION_END=$(date -u +%Y-%m-%dT%H:%M:%SZ)
echo "Migration ended: $MIGRATION_END"
```

### Step 4d: Switch Traffic

```bash
curl -X POST http://app.internal/admin/target-health-check

curl -X POST http://app.internal/admin/switch-datastore \
  -H "Content-Type: application/json" \
  -d '{"target": "new-database"}'

curl -X POST http://app.internal/admin/normal-mode
```

## 5. Validation

### Row Counts

```sql
SELECT 'source_orders' as table_name, COUNT(*) as row_count FROM source.orders
UNION ALL
SELECT 'target_orders', COUNT(*) FROM target.orders
UNION ALL
SELECT 'source_users', COUNT(*) FROM source.users
UNION ALL
SELECT 'target_users', COUNT(*) FROM target.users;
```

### Integrity Checks

```sql
-- Checksum comparison for critical tables
SELECT 'source', SUM(CHECKSUM(id, amount, created_at)) FROM source.payments
UNION ALL
SELECT 'target', SUM(CHECKSUM(id, amount, created_at)) FROM target.payments;

-- Verify no NULLs in required columns
SELECT COUNT(*) FROM target.orders WHERE customer_id IS NULL;
SELECT COUNT(*) FROM target.orders WHERE created_at IS NULL;
```

### Application Smoke Tests

```bash
./scripts/smoke-test.sh --environment=production
./scripts/performance-test.sh --target=new-db --baseline=old-db
```

| Check | Source | Target | Match | Evidence |
|-------|--------|--------|-------|----------|
| Total row count | ______ | ______ | [ ] | query output |
| Per-table counts | ______ | ______ | [ ] | validate-migration.sh output |
| Checksum payments | ______ | ______ | [ ] | query output |
| NULL checks | N/A | ______ | [ ] | query output |
| Smoke tests | N/A | ______ | [ ] | test report link |
| Performance within 10% | ______ | ______ | [ ] | dashboard link |

Evidence means a pasteable output, a file, or a dashboard snapshot — not
"looked fine". If you can't attach it, the check didn't pass.

## 6. Rollback

Trigger rollback if ANY of these occur before the rollback deadline:

- Error rate > 1% after cutover
- Any integrity check fails and the cause isn't found within 30 minutes
- Performance degradation > 50%
- Customer-facing feature broken

Past the rollback deadline, new writes exist only on the target and going
back means data loss. Fix forward instead.

```bash
## 1. Freeze writes on target
curl -X POST http://app.internal/admin/maintenance-mode

## 2. Switch application back to source
curl -X POST http://app.internal/admin/switch-datastore \
  -d '{"target": "source-database"}'

## 3. Resume operations on source
curl -X POST http://app.internal/admin/normal-mode

## 4. DO NOT DELETE target data — you need it for the postmortem
```

| Rollback step | Status | Time |
|---------------|--------|------|
| Maintenance mode activated | [ ] | ______ |
| Source restored as primary | [ ] | ______ |
| Smoke tests passed on source | [ ] | ______ |
| Target data preserved | [ ] | ______ |

## 7. After the Migration

- [ ] Monitor target for at least 24 hours before standing down
- [ ] Compare error rates pre/post migration
- [ ] Verify backups of the target are running
- [ ] Write actual durations next to every estimate in this runbook
- [ ] Schedule source cleanup (after the retention window, typically 30 days)
- [ ] Document what surprised you — that's the part the next migration needs
- [ ] Close the incident channel when stable
