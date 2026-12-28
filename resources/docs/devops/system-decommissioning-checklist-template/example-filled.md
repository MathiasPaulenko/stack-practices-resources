# Filled example — `legacy-auth-service`

This example uses the synthetic fixtures in this directory. It is realistic in shape, not a claim about a real company: the point is to show what "done with evidence" looks like when every checkbox has a link, an owner, and an exit criterion.

| Field | Value |
|---|---|
| Service / system | `legacy-auth-service` |
| Retirement owner | Priya Shah, Platform Engineering |
| Business owner | Mateo Ruiz, Identity Product |
| Security / compliance contact | Helena Brooks, Security GRC |
| Replacement or withdrawal reason | Users migrated to `identity-core`; ADR-184 approved retirement |
| Target shutdown date | 2026-12-15 |
| Irreversible deletion date | 2027-01-16, after one monthly finance cycle |
| Evidence folder / ticket | `DECOM-441` |

## Discovery evidence

The access-log pass found three distinct consumer types:

| Consumer | Evidence | Decision |
|---|---|---|
| `finance-batch` | `access-log-analysis.txt` — 3 requests to `/v1/reports/monthly` | Migrated to `identity-core` batch export on 2026-12-05 |
| `unknown-32d71a486b` | `access-log-analysis.txt` — 5 Excel requests to `/v1/users/embedded-report` | Owner identified as Revenue Operations spreadsheet; replaced by warehouse extract |
| `uptime-checker` | `access-log-analysis.txt` — 4 `/healthz` requests | Synthetic check retired, not a business dependency |

The unknown one-shot exporter (`unknown-d1516928c6`) was traced to an engineer running a manual audit export. It did not require migration, but the export was copied to the evidence folder before shutdown.

## Reversible shutdown record

| Date | Step | Evidence | Result |
|---|---|---|---|
| 2026-12-08 | Writes disabled; login remains read-only | `DECOM-441/change-1` | No write errors outside migration window |
| 2026-12-10 | Nightly sync cronjob suspended | `batch/legacy-auth-service-nightly-sync` | No downstream reconciliation failures |
| 2026-12-15 | Route removed at the internal proxy | `DECOM-441/change-3` | 410 responses begin; restoration is one proxy rollback |
| 2026-12-15 → 2027-01-05 | Observation window | Error budget, ticket queue, scheduler inventory | No business consumer reappeared |

The team did not delete data or compute during the scream test. Rollback stayed available because the proxy change, application image, database snapshot, and deployment manifest were all retained in the rollback bundle.

## Residual scan after cleanup

Command:

```bash
python scan_decommission.py --service legacy-auth-service --inventory fixtures/decommission-inventory.json
```

The fixture intentionally fails. It shows why "the app is off" is not the same as "the system is gone": six active residuals remain, including the backup DNS record, one EC2 instance, an ACM certificate, an IAM role, an alarm, and a cronjob. Terraform can recreate the backup DNS record because the IaC reference still exists. The retained S3 archive is not a failure because it has an explicit `retain` disposition and an expiry date.

## Closeout decision

| Item | Decision |
|---|---|
| Application compute | Delete after the remaining EC2 instance is stopped, snapshot-approved, and removed |
| Archive bucket | Retain until 2031-12-31 under the approved records schedule |
| Backup DNS record | Remove Terraform reference first, then remove DNS; reversing the order would let Terraform recreate it |
| IAM role | Revoke and verify with a failed authentication attempt before deletion |
| Final sign-off | Blocked until `scan_decommission.py` reports no active residuals or every review item has an owner |

The important behavior is the ordering: evidence first, reversible denial second, irreversible deletion last.
