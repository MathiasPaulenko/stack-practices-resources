# Technical Specification: <Feature or change name>

| Field | Value |
|---|---|
| Status | draft |
| Version | 0.1 |
| Owner | <owner name> |
| Reviewers | <reviewer names> |
| Approval date | <YYYY-MM-DD once approved> |
| Requirements source | <ticket, PRD, or feature-spec link and version> |

Use this file as a decision document, not as a status report. Keep the sections, replace every placeholder, and delete guidance that does not apply only after the decision is explicit.

## 1. Context and Scope

- Problem: <what is broken, missing, or too expensive today>
- Affected users or systems: <who feels the change>
- In scope: <systems, flows, and constraints this spec covers>
- Out of scope: <adjacent work reviewers might otherwise assume is included>
- Requirements source and version: <where the requirements came from>

## 2. Goals and Non-Goals

### Goals

- <observable outcome 1>
- <observable outcome 2>

### Non-Goals

- <thing you deliberately will not solve>
- <constraint or adjacent problem reviewers should not expand into>

## 3. Requirements

### Functional requirements

| ID | Requirement | Source |
|---|---|---|
| FR-1 | <observable behavior the system must provide> | <source> |
| FR-2 | <observable behavior the system must provide> | <source> |

### Non-functional requirements

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-1 | <latency, availability, cost, security, or operability requirement> | <numeric threshold with unit> | <test, metric, or review that proves it> |

## 4. Proposed Design

### Overview

<Describe the chosen design in a few paragraphs. Optimize for the reviewer who needs to challenge it, not for the person who already attended the meetings.>

### Data and contracts

<Include only the schema, API, event, or contract details that affect a decision. Link to full contracts or diagrams when they already exist.>

### Failure modes

| Failure | Detection | Behavior |
|---|---|---|
| <what breaks> | <how the system notices> | <what callers or users experience> |

## 5. Decision Ledger

Record the options that changed the design. Do not list imaginary alternatives; write down the ones someone seriously advocated for.

| ID | Option | Trade-off | Decision |
|---|---|---|---|
| ALT-1 | <alternative> | <what it improves and what it costs; rejected because ...> | Rejected |
| ALT-2 | <chosen option> | <why this trade-off is acceptable> | Accepted |

## 6. Cross-Cutting Concerns

Answer each concern or write why it does not apply. Do not leave the area blank because it is inconvenient.

- Security and privacy: <threats, data exposure, authz/authn impact>
- Observability: <metrics, logs, traces, alerts, ownership>
- Performance and scalability: <load assumptions, bottlenecks, limits>
- Cost: <infrastructure, vendor, or operational cost changes>

## 7. Rollout, Migration, and Rollback

### Rollout

<Stages, flags, cohorts, approvals, and stopping criteria.>

### Migration

<Backfills, compatibility windows, client migration, or state conversion. Write “No migration” only when that is truly the case.>

### Rollback

Rollback trigger: <measurable condition that stops the rollout>.

Rollback action: <the exact action that restores previous behavior, what happens to new state, and who can execute it>.

## 8. Testing and Acceptance

Every requirement ID from section 3 must appear here. If a requirement cannot be verified, the requirement is not ready.

| Requirement | Test or acceptance check |
|---|---|
| FR-1 | <test, inspection, or acceptance evidence> |
| FR-2 | <test, inspection, or acceptance evidence> |
| NFR-1 | <measurement and threshold check> |

## 9. Risks and Open Questions

### Risks

| Risk | Impact | Mitigation | Owner |
|---|---|---|---|
| <specific failure or adoption risk> | <what happens if it occurs> | <what reduces probability or blast radius> | <owner> |

### Open Questions

Write “None” only when review really has no open decision. Otherwise give every question an owner and a date.

| ID | Question | Owner | Due |
|---|---|---|---|
| OQ-1 | <question that still affects the design> | <owner> | <YYYY-MM-DD> |

## 10. Change Log

Add a row whenever the spec changes after review starts. Implementation drift without a row means the document is stale.

| Version | Date | Change | Author |
|---|---|---|---|
| 0.1 | <YYYY-MM-DD> | Initial draft. | <author> |
