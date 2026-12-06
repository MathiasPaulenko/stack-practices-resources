# Deployment release record — api-billing v2.4.0

Example only. The pipeline, dashboard, and log URLs use the reserved `.invalid` domain so they cannot be mistaken for real production evidence.

## 0. Release identity

| Field | Evidence |
|---|---|
| Service / version | `api-billing` / `v2.4.0` |
| Environment | `production` |
| Risk tier | `extended` — schema migration plus payment-adjacent behavior |
| Artifact digest | `sha256:7f3c9a42d16f4d5f9d31d04d9320a60f8df116cc4e5a37b44a48a0aa5e33df19` |
| Commit SHA / PR | `9d41c7e2f8a1b3d4c5e6f708192a3b4c5d6e7f80` / `https://github.example.invalid/api-billing/pull/812` |
| Pipeline run | `https://ci.example.invalid/api-billing/pipelines/48213` |
| Deployer / approver | Maya Chen / Luis Ortega |
| On-call / rollback owner | Priya Nair / Luis Ortega |
| Planned window | 2026-11-29 17:00 → 19:00 UTC |

## 1. Scope and irreversible actions

- [x] User-facing or revenue-impacting surface identified: invoice state transitions and invoice PDF generation
- [x] Irreversible actions listed: new rows may use `dispute_opened` state; no destructive migration; no customer email in this release
- [x] Compatibility rule stated: old code can run against the additive schema for 120 minutes
- [x] Rollback target is exact: `api-billing:v2.3.2`
- [x] Rollback owner agreed before deployment: Luis Ortega

## 2. Pre-deploy evidence

- [x] CI passed for the exact commit: pipeline `48213`
- [x] Artifact digest in registry matches release identity: digest ending `5e33df19`
- [x] Backup/snapshot ID recorded: `snap-api-billing-20261129-pre-v240`
- [x] Last restore test date recorded: 2026-11-28 17:35 UTC; owner: Priya Nair
- [x] Migration ID recorded: `20261128_add_invoice_dispute_state`
- [x] Migration duration measured on production-like data: 6.4 minutes on a snapshot with 2.1m invoice rows
- [x] Migration reversibility stated: reversible because the change only adds a nullable column and backfill is idempotent
- [x] Baseline error rate: 0.18% over the prior 24 hours
- [x] Baseline p95 latency: 412 ms over the prior 24 hours
- [x] Business metric baseline: `successful_invoices_per_minute` = 83.5 over the prior weekday hour
- [x] Rollback trigger: error rate above 0.75% for 3 minutes, p95 above 650 ms for 5 minutes, or successful invoices down more than 15% from baseline
- [x] Rollback time-box agreed: 15 minutes
- [x] Dashboard/log/query links ready: Grafana release dashboard and release-scoped log query
- [x] Stakeholder update handled in release thread: `https://chat.example.invalid/api-billing/releases/2026-11-29-v240`

## 3. Execution record

| Time (UTC) | Step | Traffic | Evidence / link | Result |
|---|---:|---:|---|---|
| 17:04 | migration job | 0% | migration job `migrate-48213-01` | passed in 5.9 minutes |
| 17:12 | canary | 5% | release dashboard | held 10 minutes |
| 17:25 | second stage | 25% | release dashboard | held 20 minutes |
| 17:49 | promotion | 100% | deployment event `deploy-48213-prod` | promoted |

- [x] Deployment order followed: migration first because the schema change was additive and old code tolerated it
- [x] No manual production change outside the recorded pipeline

## 4. Verification and observation

- [x] Smoke tests passed against production: `smoke-48213-prod`
- [x] Error rate after 30 minutes: 0.21% vs baseline 0.18%
- [x] p95 after 30 minutes: 438 ms vs baseline 412 ms
- [x] Business metric after 30 minutes: 86.1 successful invoices/minute vs baseline 83.5
- [x] Logs/traces checked for new error signatures: no new `invoice_state` errors in the release query
- [x] Observation window chosen from risk tier: 120 minutes
- [x] Feature flag state recorded: `invoice-dispute-state` = `internal-users`
- [x] Cleanup scheduled: remove transitional serializer branch in ticket `BILL-1042`, due 2026-12-13

## 5. Decision and close-out

| Decision | Value |
|---|---|
| Final state | promoted |
| Detection + decision time | 4 minutes for the 5% canary review |
| Rollback execution time | not used |
| Did rollback fit the time-box? | not used |
| Deployer sign-off | Maya Chen, 2026-11-29 18:42 UTC |
| On-call sign-off | Priya Nair, 2026-11-29 18:45 UTC |
| Follow-up owner | Luis Ortega |
| Post-incident or review link | none — no incident opened |

The machine-readable copy of this example is `release-record.good.yaml`. It passes `validate-release-record.py`.
