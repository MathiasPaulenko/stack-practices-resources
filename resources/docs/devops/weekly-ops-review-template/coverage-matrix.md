# Coverage matrix — weekly production/operations review fields

Statuses reflect the public templates reviewed on 2026-12-14. `partial` means the source touches the signal but does not make it a standing field in the weekly artifact.

| Field | Google SRE | PagerDuty On-Call | Cortex OpEx | Stoa Reliability | This template |
|---|---|---|---|---|---|
| previous action item review | yes | no | yes | partial | yes |
| incident/outage review | yes | yes | yes | yes | yes |
| recurring incident themes | partial | partial | partial | yes | yes |
| paging events | yes | yes | yes | no | yes |
| non-paging signals | yes | partial | no | partial | yes |
| unactionable alert decisions | yes | yes | partial | no | yes |
| monitoring changes and silences | yes | partial | no | no | yes |
| planned production changes | yes | no | no | partial | yes |
| SLO/error budget consequence | partial | no | yes | yes | yes |
| on-call load and pain | partial | yes | partial | no | partial |
| cloud cost / efficiency | no | no | yes | no | yes |
| owner, due date, and done means | partial | partial | partial | partial | yes |

Sources: Google SRE example production meeting minutes and production meeting chapter; PagerDuty On-Call Review; Cortex OpEx/DRIVE review documentation; Stoa SRE Reliability Review. Full URLs are in the README.
