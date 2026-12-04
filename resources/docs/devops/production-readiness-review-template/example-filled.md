# PRR: notification-service — Go microservice, Tier 1

> Review date: 2026-07-11 · Release target: 2026-07-20

## Review Findings

| Domain | Finding | Risk | Blocks? | Mitigation | Owner | Due |
|--------|---------|------|---------|------------|-------|-----|
| Observability | No WebSocket connection dashboard | Medium | No | Dashboard in launch sprint | alice | 07-15 |
| Alerting | Rejected connections not alerted | High | Yes | Alert wired and tested | bob | 07-14 |
| Security | JWT validation missing expiry test | High | Yes | Test added to CI | carol | 07-14 |
| Documentation | No rollback runbook | Medium | No | Runbook + walkthrough | alice | 07-16 |
| Operational | On-call not trained on WebSocket | Medium | No | Training session | platform | 07-18 |

## Sign-Off

| Role | Name | Decision |
|------|------|----------|
| Engineering owner | alice | Conditional |
| Product owner | dave | Approve |
| Security reviewer | carol | Approve — expiry test merged |
| SRE / Platform | bob | Conditional |

## Decision

Conditional pass. Two High findings (alerting, security) block until
closed — both due before the release target. The three Mediums ship
tracked with owners and dates.
