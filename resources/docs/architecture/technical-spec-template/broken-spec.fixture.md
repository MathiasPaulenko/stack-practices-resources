# Technical Specification: Broken Import Recovery

| Field | Value |
|---|---|
| Status | approved |
| Version | 1.0 |
| Owner | TBD |
| Reviewers | Priya Shah |
| Approval date | TBD |
| Requirements source | PRODUCT-999 |

## 1. Context and Scope

Imports fail sometimes. This spec covers recovery.

## 2. Goals and Non-Goals

### Goals

- Make imports reliable.

### Non-Goals

- Everything else.

## 3. Requirements

### Functional requirements

| ID | Requirement | Source |
|---|---|---|
| FR-1 | Resume failed imports. | PRODUCT-999 |
| FR-2 | Report bad rows. | PRODUCT-999 |

### Non-functional requirements

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-1 | Replay should be fast. | fast | load test |

## 4. Proposed Design

The worker retries the file.

## 5. Options

We considered reprocessing the file but chose checkpoints.

## 6. Cross-Cutting Concerns

- Performance: it should scale.

## 7. Rollout, Migration, and Rollback

### Rollout

Roll out gradually.

### Migration

No migration.

### Rollback

Roll back if necessary.

## 8. Testing and Acceptance

| Requirement | Test or acceptance check |
|---|---|
| FR-1 | Test a retry. |
| NFR-1 | Run a load test. |

## 9. Risks and Open Questions

### Risks

| Risk | Impact | Mitigation | Owner |
|---|---|---|---|
| Replay fails | Bad imports | Retry harder | Maya |

### Open Questions

| ID | Question | Owner | Due |
|---|---|---|---|
| OQ-1 | Who can force replay? |  |  |

## 10. Change Log

| Version | Date | Change | Author |
|---|---|---|---|
