# Deployment release record — `<service>` `<version>`

Use one record per release. A checkbox is not complete until the evidence column contains a link, ID, measured value, or named decision.

## 0. Release identity

| Field | Evidence |
|---|---|
| Service / version | `<service>` / `<version>` |
| Environment | `production` |
| Risk tier | `routine` / `extended` / `first-go-live` |
| Artifact digest | `sha256:<64-char-digest>` |
| Commit SHA / PR | `<commit>` / `<pull-request-url>` |
| Pipeline run | `<pipeline-url>` |
| Deployer / approver | `<name>` / `<name>` |
| On-call / rollback owner | `<name>` / `<name>` |
| Planned window | `<start>` → `<end>` |

## 1. Scope and irreversible actions

- [ ] User-facing or revenue-impacting surface identified: `<scope>`
- [ ] Irreversible actions listed: emails sent, data written, destructive migrations, external side effects, or `none`
- [ ] If migration applies, compatibility rule stated: old code can run against the new schema for `<N>` minutes
- [ ] Rollback target is exact: `<image-tag-or-release>`
- [ ] Rollback owner agreed before deployment: `<name>`

## 2. Pre-deploy evidence

- [ ] CI passed for the exact commit: `<pipeline-url>`
- [ ] Artifact digest in registry matches release identity: `<digest-or-registry-url>`
- [ ] Backup/snapshot ID recorded: `<snapshot-id>`
- [ ] Last restore test date recorded: `<date>`; owner: `<name>`
- [ ] Migration ID recorded or `not applicable`: `<migration-id>`
- [ ] Migration duration measured on production-like data: `<minutes>`; environment: `<staging/snapshot>`
- [ ] Migration reversibility stated: `reversible` / `forward-fix only` / `not reversible`
- [ ] Baseline error rate: `<percent>` over `<window>`
- [ ] Baseline p95/p99 latency: `<ms>` over `<window>`
- [ ] Business metric baseline: `<metric>` = `<value>` over `<window>`
- [ ] Rollback trigger written with numbers and time-box: `<trigger>`
- [ ] Rollback time-box agreed: `<minutes>` minutes
- [ ] Dashboard/log/query links ready: `<links>`
- [ ] Stakeholder update handled with the rollout communication template: `<thread-or-ticket-url>`

## 3. Execution record

| Time (UTC) | Step | Traffic | Evidence / link | Result |
|---|---:|---:|---|---|
| `<time>` | start | `0%` | `<link>` | `<result>` |
| `<time>` | first stage | `<percent>` | `<link>` | `<result>` |
| `<time>` | promote/hold/rollback | `<percent>` | `<link>` | `<result>` |

- [ ] Deployment order followed: `<migration-first/code-first/parallel>` because `<reason>`
- [ ] No manual production change was made outside the recorded pipeline, or the exception is documented here: `<exception>`

## 4. Verification and observation

- [ ] Smoke tests passed against production: `<test-run-url>`
- [ ] Error rate after `<N>` minutes: `<value>` vs baseline `<value>`
- [ ] p95/p99 after `<N>` minutes: `<value>` vs baseline `<value>`
- [ ] Business metric after `<N>` minutes: `<value>` vs baseline `<value>`
- [ ] Logs/traces checked for new error signatures: `<query-url>`
- [ ] Observation window length chosen from risk tier: `<minutes>`
- [ ] Feature flag state recorded: `<flag>` = `<state>`
- [ ] Cleanup or contract step scheduled, if expand-and-contract applies: `<ticket-or-date>`

## 5. Decision and close-out

| Decision | Value |
|---|---|
| Final state | `promoted` / `rolled back` / `forward-fixed` |
| Detection + decision time | `<minutes>` |
| Rollback execution time, if used | `<minutes>` |
| Did rollback fit the time-box? | `yes` / `no` / `not used` |
| Deployer sign-off | `<name, timestamp>` |
| On-call sign-off | `<name, timestamp>` |
| Follow-up owner | `<name>` |
| Post-incident or review link | `<url-or-none>` |

Machine-readable companion: keep the same facts in `release-record.yaml` and validate it with `python validate-release-record.py release-record.yaml` before closing the release.
