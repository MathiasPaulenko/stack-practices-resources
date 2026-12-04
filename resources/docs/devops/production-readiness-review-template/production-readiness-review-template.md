# Production Readiness Review: `<Service / Feature Name>`

> Reviewer: ______ | Date: ______ | Status: Pass / Conditional / Fail
> Service owner: ______ | Team: ______ | Release target: ______

A box only gets checked with an artifact attached — a dashboard link, a runbook URL, a test run. "We have that" doesn't count.

---

## 1. Service Definition

| Check | Evidence to attach |
|-------|--------------------|
| Service purpose documented; on-call understands it |  |
| Service tier defined (1 / 2 / 3) |  |
| Upstream and downstream dependencies documented |  |
| Each dependency marked hard or soft, with its failure impact |  |
| Data classification set (Public / Internal / Confidential / Restricted) |  |

## 2. Architecture and Code Quality

| Check | Evidence to attach |
|-------|--------------------|
| Architecture reviewed by a senior engineer or architect |  |
| Code follows team standards: linting, formatting, coverage |  |
| No known vulnerabilities in dependencies |  |
| Secrets live in the secret manager, not in config files |  |
| No single point of failure without a documented mitigation |  |

## 3. Testing

| Check | Evidence to attach |
|-------|--------------------|
| Unit coverage above the team minimum (usually 70–80%) |  |
| Integration tests cover external dependencies and critical paths |  |
| Load tests confirm the service handles expected peak traffic |  |
| Failure injection verifies graceful degradation |  |
| End-to-end tests cover the user journey |  |

## 4. Observability

| Check | Evidence to attach |
|-------|--------------------|
| RED metrics emitted: rate, errors, duration |  |
| Logs structured, correlated with trace IDs, queryable |  |
| Distributed tracing on cross-service calls |  |
| Dashboards for service health and key business metrics |  |
| Alerts have severity and thresholds set |  |
| SLO/SLI targets defined for the service |  |
| Logs scrub secrets and PII |  |
| On-call can tell symptoms from causes |  |

## 5. Reliability and Resilience

| Check | Evidence to attach |
|-------|--------------------|
| Health check endpoint used by the load balancer |  |
| Circuit breakers or bulkheads against cascading failures |  |
| Timeouts and retries set on external calls |  |
| Rate limiting on public or partner-facing endpoints |  |
| Database connections pooled and bounded |  |
| Service degrades gracefully when dependencies fail |  |

## 6. Deployment and Release

| Check | Evidence to attach |
|-------|--------------------|
| CI/CD pipeline exists and is green |  |
| Deploys automated; no manual production changes |  |
| Canary or staged rollout for high-tier services |  |
| Feature flags for risky or irreversible changes |  |
| Migrations backward-compatible or with a tested rollback |  |
| Rollback documented and tested within 30 days |  |

## 7. Security

| Check | Evidence to attach |
|-------|--------------------|
| Authentication and authorization implemented correctly |  |
| Input validation and sanitization against injection |  |
| TLS 1.2+ enforced in transit |  |
| Sensitive data encrypted at rest |  |
| Security review done for auth, payment, or data-handling changes |  |
| Penetration test or scan findings remediated |  |

## 8. Data and State

| Check | Evidence to attach |
|-------|--------------------|
| Schema changes reviewed for performance impact |  |
| Backups configured; restore verified within 90 days |  |
| Recovery targets set (RPO/RTO) for stateful data |  |
| Retention policies documented and enforced |  |
| GDPR / CCPA requirements met for user data |  |
| Migration scripts idempotent or reversible |  |

## 9. Documentation

| Check | Evidence to attach |
|-------|--------------------|
| README covers build, test, and run locally |  |
| API documentation current (OpenAPI or equivalent) |  |
| Runbooks for deploy, rollback, common incidents, escalation |  |
| On-call handoff doc updated with recent changes |  |
| ADRs cover the major design choices |  |

## 10. Operational Readiness

| Check | Evidence to attach |
|-------|--------------------|
| On-call rotation staffed and trained on this service |  |
| Paging reaches the right people with useful context |  |
| Escalation path documented; contacts verified |  |
| Runbooks tested by someone who didn't write them |  |
| Support or CX briefed on the launch, known issues, and how to escalate |  |
| Post-deployment verification defined and automated where possible |  |

---

## Review Notes

| Item | Finding | Risk | Blocks launch? | Mitigation / action | Owner | Due |
|------|---------|------|----------------|---------------------|-------|-----|
| ______ | ______ | High / Medium / Low | Yes / No | ______ | ______ | ______ |

Risk rubric:

- **High** — if it fails in the first week, you can't detect it, can't undo it, or can't reach whoever fixes it. Blocks launch: close it, or get written risk acceptance from the service owner and SRE.
- **Medium** — degrades operability or slows incident response, but a workaround exists. Doesn't block: owner and due date within 30 days.
- **Low** — annoyance or polish; failure is visible and recoverable. Tracked; revisited at the next re-review.

Decision rules:

- **Fail** — any High without an owner and a date, or the service owner disputes the gap is real. Fix and reschedule.
- **Conditional** — every High has an owner, a date, and a mitigation the reviewer accepts. Launch allowed; Mediums ship tracked.
- **Pass** — no open Highs.

## Sign-Off

| Role | Name | Date | Decision |
|------|------|------|----------|
| Engineering owner | ______ | ______ | Approve / Conditional / Block |
| Product owner | ______ | ______ | Approve / Conditional / Block |
| Security reviewer | ______ | ______ | Approve / Conditional / Block |
| SRE / Platform | ______ | ______ | Approve / Conditional / Block |
