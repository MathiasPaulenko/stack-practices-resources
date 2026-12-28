# Decommissioning evidence checklist — `<service-name>`

Use one copy per system. A checkbox is not complete because someone agrees with it; it is complete when the evidence link exists and the exit criterion is true.

| Field | Value |
|---|---|
| Service / system | `<name>` |
| Retirement owner | `<name, team>` |
| Business owner | `<name, team>` |
| Security / compliance contact | `<name or n/a>` |
| Replacement or withdrawal reason | `<link or decision>` |
| Target shutdown date | `<date>` |
| Irreversible deletion date | `<date or explicitly undecided>` |
| Evidence folder / ticket | `<link>` |

## 0. Stop conditions

Do not continue while any of these are true.

- [ ] No owner can approve the retirement. **Evidence:** `<link>`
- [ ] The replacement path is not measurable for every remaining workload. **Evidence:** `<link>`
- [ ] Required records cannot be read without the system being retired. **Evidence:** `<restore test>`
- [ ] A legal hold, contract, or audit blocks deletion. **Evidence:** `<link>`
- [ ] Rollback would require rebuilding unknown infrastructure or data. **Evidence:** `<rollback note>`

## 1. Scope and ownership

| Check | Owner | Evidence | Reversible? | Exit criterion | Status |
|---|---|---|---|---|---|
| Name the exact capability being retired, not just the host or repository. | `<owner>` | `<scope note>` | n/a | Consumers and approvers use the same boundary. | `<open/done>` |
| Confirm business owner, technical owner, and incident contact. | `<owner>` | `<catalog link>` | n/a | All three are named people or teams. | `<open/done>` |
| Record success criteria and explicit exceptions. | `<owner>` | `<decision record>` | n/a | Exceptions have owners and review dates. | `<open/done>` |

## 2. Discover what still depends on it

| Check | Owner | Evidence | Reversible? | Exit criterion | Status |
|---|---|---|---|---|---|
| Analyze access logs long enough to cover the business cadence. | `<owner>` | `<query/output>` | yes | Every consumer is mapped to an owner or marked unknown. | `<open/done>` |
| Search for batch, monthly, quarter-end, annual, retry, and failure-path consumers. | `<owner>` | `<scheduler/output>` | yes | At least one full relevant cadence is covered or an exception is signed. | `<open/done>` |
| Identify BI extracts, spreadsheets, service accounts, API keys, webhooks, and manual exports. | `<owner>` | `<inventory>` | yes | Hidden consumers have migration or shutdown decisions. | `<open/done>` |
| Inspect DNS, load balancers, reverse proxies, queues, schedulers, CI/CD, and IaC references. | `<owner>` | `<inventory scan>` | yes | Infrastructure associations are listed, not assumed. | `<open/done>` |
| Migrate or redirect every known consumer before disabling access. | `<owner>` | `<migration links>` | yes | Known-production traffic is zero or explicitly exempted. | `<open/done>` |

## 3. Data, records, and rollback material

| Check | Owner | Evidence | Reversible? | Exit criterion | Status |
|---|---|---|---|---|---|
| Classify records and confirm retention, legal hold, privacy, and deletion duties. | `<owner>` | `<approval>` | n/a | Duties are explicit per data class. | `<open/done>` |
| Export or archive required data in a format readable without the old system. | `<owner>` | `<archive location>` | yes | Archive does not require the retiring application to open. | `<open/done>` |
| Restore a representative archive sample and record the result. | `<owner>` | `<restore test>` | yes | Data can be read and reconciled. | `<open/done>` |
| Preserve the artifacts needed for rollback: configuration, schemas, images/packages, runbooks, and access notes. | `<owner>` | `<rollback bundle>` | yes | Rollback does not depend on the production system staying alive. | `<open/done>` |
| Define what will be deleted, what will be retained, and when each retention expires. | `<owner>` | `<retention table>` | n/a | No ambiguous "keep forever" entries. | `<open/done>` |

## 4. Identity, contracts, and external obligations

| Check | Owner | Evidence | Reversible? | Exit criterion | Status |
|---|---|---|---|---|---|
| Inventory users, SSO groups, service accounts, certificates, API keys, tokens, and secrets. | `<owner>` | `<iam export>` | yes | Every credential is retained intentionally or queued for revocation. | `<open/done>` |
| Check vendor contracts, licenses, support subscriptions, domains, and cancellation notice periods. | `<owner>` | `<contract note>` | yes | Notice deadlines and termination owners are recorded. | `<open/done>` |
| Notify consumers and operational stakeholders with dates, impact, rollback contact, and escalation path. | `<owner>` | `<notice link>` | yes | Required notices were sent before the deadline. | `<open/done>` |

## 5. Reversible shutdown

| Check | Owner | Evidence | Reversible? | Exit criterion | Status |
|---|---|---|---|---|---|
| Move the system to read-only or disable writes first where possible. | `<owner>` | `<change record>` | yes | Reads still work or the limitation is approved. | `<open/done>` |
| Stop outbound jobs and integrations before removing inbound access. | `<owner>` | `<job list>` | yes | The system stops writing to downstream systems. | `<open/done>` |
| Disable access through a reversible control such as routing, authentication, or network policy. | `<owner>` | `<change record>` | yes | Service can be restored without a rebuild. | `<open/done>` |
| Run the scream test: watch for errors, tickets, retries, hidden jobs, and cost/traffic signals. | `<owner>` | `<dashboard/log output>` | yes | The observation window covers the agreed cadence. | `<open/done>` |
| Keep the rollback owner and restoration deadline active during observation. | `<owner>` | `<oncall note>` | yes | Someone can reverse the shutdown inside the agreed time. | `<open/done>` |

## 6. Irreversible deletion and cleanup

| Check | Owner | Evidence | Reversible? | Exit criterion | Status |
|---|---|---|---|---|---|
| Confirm the observation exit criterion before deleting anything irreversible. | `<owner>` | `<approval>` | no | Approval references the actual observation evidence. | `<open/done>` |
| Remove compute, containers, databases, queues, load balancers, addresses, disks, snapshots, and backups not approved for retention. | `<owner>` | `<change/output>` | no | Resources are absent or intentionally retained. | `<open/done>` |
| Remove DNS entries, certificates, health checks, dashboards, alert rules, log groups, and cost allocation tags. | `<owner>` | `<scan output>` | no | Negative evidence exists for each layer. | `<open/done>` |
| Revoke credentials and secrets; verify revocation rather than only requesting it. | `<owner>` | `<failed auth/output>` | no | Old credentials can no longer authenticate. | `<open/done>` |
| Remove or tombstone code, CI/CD pipelines, IaC state, deployment configuration, and documentation references. | `<owner>` | `<pull requests>` | no | Automation cannot recreate or repoint the service. | `<open/done>` |
| Run the residual-resource scan after cleanup and attach the output. | `<owner>` | `<scan output>` | no | No active residuals; review items have owners. | `<open/done>` |

## 7. Closeout and evidence pack

| Check | Owner | Evidence | Reversible? | Exit criterion | Status |
|---|---|---|---|---|---|
| Verify billing and cost allocation after the next invoice or cost-report cycle. | `<owner>` | `<cost report>` | n/a | No unexplained recurring cost remains. | `<open/done>` |
| Update service catalog, architecture diagrams, dependency maps, runbooks, and inventory. | `<owner>` | `<links>` | n/a | The service appears as retired, with archive location and date. | `<open/done>` |
| Record final approval from business, technical, security/compliance, and data owners where required. | `<owner>` | `<signoff>` | n/a | Sign-off links to evidence, not just conversation. | `<open/done>` |
| Record exceptions, retained resources, expiry dates, and the next review date. | `<owner>` | `<exception register>` | n/a | Every retained item has an owner and expiry. | `<open/done>` |
