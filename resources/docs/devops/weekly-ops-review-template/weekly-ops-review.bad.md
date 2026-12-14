# Weekly Ops Review: 2026-07-06 to 2026-07-12

> Synthetic worked example generated from `week.example.json`; names and services are fictional, but the calculations and validation chain are real.

**Facilitator:** Marta Ruiz
**Attendees:** team — auth-service owner; @bob — cache/platform owner; @charlie — FinOps analyst; @dana — incident commander rotation
**Data sources:** incident tracker export, PagerDuty analytics, Prometheus SLO dashboard, AWS Cost Explorer, deploy log

## 1. Previous action items

| ID | Action | Owner | Due | Status | Evidence or decision |
|---|---|---|---|---|---|
| PA-31 | Right-size the checkout worker EC2 family | @charlie | 2026-07-08 | Done | m7g migration completed; compute spend fell $300/week |
| PA-32 | Add synthetic checkout probe to the customer journey dashboard | @bob | 2026-07-10 | In progress — stale | Probe exists in staging but has no production alert; owner reset the due date |
| PA-33 | Document auth-service failover rollback | team | 2026-07-09 | Done | Runbook linked in incident channel |

## 2. Week at a glance

| Metric | This week | Last week | Trend | Target |
|---|---:|---:|:---:|---|
| Incidents | 3 | 2 | ↑ | ≤ 2 |
| SEV-1/SEV-2 incidents | 1 | 0 | ↑ | 0 |
| Mean time to detect | 6 min | 5 min | ↑ | ≤ 5 min |
| Mean time to resolve | 22 min | 18 min | ↑ | ≤ 30 min |
| Paging alerts | 9 | 5 | ↑ | ≤ 7 |
| Off-hours pages | 5 | 2 | ↑ | ≤ 2 |
| Unactionable paging alerts | 44% | 20% | ↑ | < 20% |
| Cloud cost | $12 450 | $11 800 | ↑ | ≤ $15 000 |
| Error budget remaining | 42% | 65% | ↓ | > 50% |

### Warnings
- Cloud cost increased 5.5% week over week; identify the driver and owner before the meeting ends.
- Error budget remaining (42%) is below the agreed floor (50%); review release risk explicitly.
- Unactionable paging alerts are 44%; tune, silence with expiry, or remove the noisy alert.

The week was dominated by a SEV-1 auth-service saturation incident and a cache eviction spike. Both consumed paging capacity. Cost is the second escalation: S3 egress jumped after the new export feature shipped, and the total trend is now above the 5% review threshold.

## 3. Incidents and themes

| ID | Severity | Service | Root cause | MTTD | MTTR | Customer impact | Follow-up | Owner | Status |
|---|---|---|---|---|---|---|---|---|---|
| INC-1042 | SEV-1 | auth-service | Connection pool exhaustion during the Tuesday traffic peak | 3 min | 27 min | 1 200 users saw intermittent login failures for 22 minutes | Raise pool headroom and add saturation alert | team | Open |
| INC-1044 | SEV-3 | cache | Cache eviction storm after a key-shape change | 6 min | 18 min | Dashboard p95 latency doubled; no hard outage | Version cache keys and alert on eviction rate | @bob | Open |
| INC-1045 | SEV-3 | postgres-main | Slow query introduced by billing export deploy | 8 min | 21 min | Internal reporting delayed; no customer-facing impact | Add query plan review to export migrations | @dana | Done |

### Themes that need action

| Theme | Occurrences | Services | Why it matters | Action |
|---|---|---|---|---|
| Saturation signals are still discovered by symptoms | 2 incidents | auth-service, cache | MTTD only narrowly missed the 5-minute target, and both incidents were visible earlier in pool and eviction metrics than in customer symptoms. | Create saturation alerts before expanding traffic tests |
| Export feature crossed reliability and cost boundaries | 1 incident + 1 cost driver | postgres-main, S3 | The same feature created query load and a 40% data-transfer increase; a product-only review would have missed the operational coupling. | Require export migrations to include query plan and egress estimates |

## 8. Cloud cost

| Category | This week | Last week | Delta | Budget | Notes |
|---|---|---|---|---|---|
| Compute | $5 200 | $4 900 | +6% | $6 000 | Right-sizing offset part of the traffic growth |
| Storage | $1 650 | $1 600 | +3% | $2 000 | Normal growth |
| Data transfer | $2 100 | $1 500 | +40% | $1 800 | 40% increase driven by billing export egress |
| Managed services | $3 500 | $3 800 | -8% | $4 200 | Lower after worker migration |

### Efficiency measure

| Measure | This week | Last week | Target | Notes |
|---|---|---|---|---|
| Cost per million successful API requests | $41.50 | $38.90 | < $45.00 | Still inside target, but rising because export traffic grew faster than successful requests |

### Cost drivers and actions

| Driver | Evidence | Action | Owner | Due |
|---|---|---|---|---|
| S3 egress from billing export | Data transfer rose $600 week over week after the export rollout | Compress exports and move internal consumers to same-region endpoints | @charlie | 2026-07-17 |

## 9. Risks and escalations

| Risk | Signal | Impact | Mitigation | Owner | Escalation |
|---|---|---|---|---|---|
| auth-service error budget is burning faster than planned | Budget remaining fell from 65% to 42% in one week | A second SEV-2 could push the budget into the freeze band during the launch window | Saturation alert + deploy gate below 25% budget | team | Engineering manager if budget reaches 35% before next review |

## 10. New action items

| Priority | Action | Owner | Due | Done means |
|---|---|---|---|---|
| P1 | Raise auth-service pool headroom and add saturation alert | team | next week | done |
| P1 | Version cache keys and alert on eviction-rate spikes | @bob | 2026-07-16 | Eviction alert tested with a staged key-shape change |
| P2 | Compress billing exports and move internal consumers to same-region endpoints | @charlie | 2026-07-17 | Data-transfer cost returns below $1 800/week or exception documented |
| P2 | Remove worker CPU paging and verify ticket creation | @bob | 2026-07-14 | No page during next batch window; ticket appears in operations queue |
