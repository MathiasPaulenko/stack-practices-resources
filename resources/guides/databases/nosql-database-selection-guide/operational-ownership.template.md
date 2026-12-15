# Operational Ownership Matrix

Use this matrix before choosing a database. Fill it with the people and hours your team actually has, not with the operating model you wish you had. Mark unknowns as `unknown`; an unknown operational task is a selection risk, not a neutral score.

## Candidate: `<engine-and-deployment>`

| Operational task | Owner in month one | Expected monthly effort | Evidence or drill | Risk if nobody owns it |
|---|---|---:|---|---|
| Restore from backup | `<person/team>` | `<hours>` | `<date/result/unknown>` | `<impact>` |
| Version upgrade | `<person/team>` | `<hours>` | `<date/result/unknown>` | `<impact>` |
| Scale capacity up or down | `<person/team>` | `<hours>` | `<date/result/unknown>` | `<impact>` |
| Recover a failed node or zone | `<person/team>` | `<hours>` | `<date/result/unknown>` | `<impact>` |
| Investigate a hot partition or shard | `<person/team>` | `<hours>` | `<date/result/unknown>` | `<impact>` |
| Repair or compact data files | `<person/team>` | `<hours>` | `<date/result/unknown/not-applicable>` | `<impact>` |
| Rotate credentials and review access | `<person/team>` | `<hours>` | `<date/result/unknown>` | `<impact>` |
| Reconcile billing or usage anomaly | `<person/team>` | `<hours>` | `<date/result/unknown>` | `<impact>` |

## Decision notes

- Which row is most likely to page someone at 03:00?
- Which row has never been rehearsed?
- Which rows disappear in a managed service, and which rows merely change shape?
- What labor cost should be added to the infrastructure estimate?
