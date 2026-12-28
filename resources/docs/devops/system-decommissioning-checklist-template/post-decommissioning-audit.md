# Post-decommissioning audit — `<service-name>`

Run this audit after one full billing cycle, or after the longest business cadence covered by the shutdown observation window. It is not a second dependency-discovery pass. Its job is to catch residual cost, recreated infrastructure, stale credentials, and archive gaps before the evidence pack is treated as final.

| Field | Value |
|---|---|
| Service / system | `<name>` |
| Audit owner | `<name, team>` |
| Shutdown date | `<date>` |
| Audit date | `<date>` |
| Evidence folder / ticket | `<link>` |

## 1. Cost and inventory

| Check | Owner | Evidence | Exit criterion | Status |
|---|---|---|---|---|
| Reconcile the billing or cost-export view for the service tag, account, project, or namespace. | `<owner>` | `<cost report>` | No unexplained recurring charge remains. | `<open/done>` |
| Re-run the residual-resource scan against a fresh normalized inventory. | `<owner>` | `<scan output>` | Exit code is `0`, or every non-clean item has an approved retention/expiry record. | `<open/done>` |
| Check that IaC, CI/CD, and deployment configuration cannot recreate DNS, compute, jobs, or monitoring. | `<owner>` | `<repository/state links>` | No active reference points to the retired capability. | `<open/done>` |

## 2. Access and credentials

| Check | Owner | Evidence | Exit criterion | Status |
|---|---|---|---|---|
| Test representative old credentials, certificates, tokens, or service-account paths. | `<owner>` | `<failed auth evidence>` | Access fails because it was revoked, not because the network path is down. | `<open/done>` |
| Confirm SSO groups, entitlement reviews, secrets rotation, and vault entries no longer grant access. | `<owner>` | `<iam/vault export>` | No unexplained grant remains. | `<open/done>` |
| Verify vendor, webhook, API, and callback integrations are disabled or expired. | `<owner>` | `<vendor/webhook evidence>` | No external system can still write through the old integration. | `<open/done>` |

## 3. Records and recovery

| Check | Owner | Evidence | Exit criterion | Status |
|---|---|---|---|---|
| Open a fresh sample from the archive without using the retired application. | `<owner>` | `<retrieval test>` | The sample is readable and reconciles with expected records. | `<open/done>` |
| Confirm retention expiry dates, legal holds, privacy duties, and deletion owners are still accurate. | `<owner>` | `<retention table>` | Every retained item has an owner and expiry/review date. | `<open/done>` |
| Delete only the rollback material whose retention expired and whose destruction is approved. | `<owner>` | `<deletion record>` | No rollback artifact is deleted before its approved date. | `<open/done>` |

## 4. Operational memory

| Check | Owner | Evidence | Exit criterion | Status |
|---|---|---|---|---|
| Confirm dashboards, alerts, synthetic checks, on-call docs, and dependency maps no longer present the service as active. | `<owner>` | `<links/screenshots>` | No active operational path relies on the retired system. | `<open/done>` |
| Review screams, tickets, retries, or manual workarounds recorded after shutdown. | `<owner>` | `<incident/ticket query>` | Every signal is closed as expected, migrated, or accepted with an owner. | `<open/done>` |
| Update the tombstone with the audit result, exceptions, and next review date. | `<owner>` | `<catalog/wiki link>` | A future engineer can find what happened without resurrecting the system. | `<open/done>` |

## Audit result

- Result: `<pass / pass with exceptions / fail>`
- Exceptions still open: `<links or none>`
- Next review date: `<date or n/a>`
- Final approval: `<name, role, date>`
