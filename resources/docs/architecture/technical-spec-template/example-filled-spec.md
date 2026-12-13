# Technical Specification: Orders Service v2 Validation Migration

| Field | Value |
|---|---|
| Status | approved |
| Version | 1.2 |
| Owner | Maya Chen |
| Reviewers | Priya Shah, Tomás Vega, Alex Romero |
| Approval date | 2026-01-20 |
| Requirements source | PRODUCT-4821, feature spec v1.4 |

## 1. Context and Scope

Checkout currently validates order payloads in three places: the web checkout service, the mobile API adapter, and a batch import worker. The rules have drifted. In November 2025, 1.8% of failed checkouts came from validation mismatches rather than real inventory or payment problems.

This spec covers moving customer-checkout validation into the Orders Service v2 validation endpoint. It applies to web and mobile checkout. It does not change batch imports, payment authorization, inventory reservation, or pricing calculation.

The requirements come from PRODUCT-4821 version 1.4, approved by product on 2026-01-09.

## 2. Goals and Non-Goals

### Goals

- Give web and mobile checkout one validation path with one error contract.
- Make validation decisions traceable back to the payload, rule version, and service response.
- Roll out without increasing checkout failure rate or p95 latency beyond the agreed budget.

### Non-Goals

- Redesigning inventory reservation or stock allocation.
- Changing payment authorization or fraud checks.
- Backfilling historical validation decisions.
- Exposing the endpoint as a public partner API in this phase.

## 3. Requirements

### Functional requirements

| ID | Requirement | Source |
|---|---|---|
| FR-1 | Orders Service exposes `POST /v2/orders/validate` with a normalized pass/fail result and machine-readable error codes. | PRODUCT-4821 |
| FR-2 | Checkout uses the Orders Service validation result before payment authorization and preserves the existing user-facing error copy. | PRODUCT-4821 |
| FR-3 | Every validation response carries a `validation_id` that support can use to find the decision in logs. | Support review 2026-01-12 |

### Non-functional requirements

| ID | Requirement | Target | Verification |
|---|---|---|---|
| NFR-1 | Added checkout latency from validation remains low. | p95 added latency below 75 ms at 600 requests/s | Staging load test with production-shaped payloads |
| NFR-2 | Validation failures caused by service errors stay inside the checkout error budget. | below 0.20% of checkout attempts over 7 days | Canary dashboard comparing error rates by cohort |

## 4. Proposed Design

### Overview

Orders Service owns validation orchestration. Checkout sends the normalized order payload to `POST /v2/orders/validate` before payment authorization. The endpoint runs schema validation, tenant feature checks, inventory eligibility, and pricing-version compatibility in one request. It returns `valid`, a list of machine-readable violations, the active rule-set version, and a `validation_id`.

Checkout treats user-correctable violations as a failed checkout with the existing copy. It treats service timeouts and 5xx responses as infrastructure failures and uses the current local validation path only while the rollout flag allows fallback. That fallback is temporary; keeping it forever would preserve the drift this project is meant to remove.

### Data and contracts

The response contract is additive and small:

```json
{
  "valid": false,
  "validation_id": "val_01JZK0M2C6",
  "rule_set_version": "2026.01.2",
  "violations": [
    {"code": "INVENTORY_UNAVAILABLE", "field": "items[2].sku", "retryable": false}
  ]
}
```

`validation_id` is stored in the checkout attempt log. Payloads are not written to application logs; the validation record stores only payload hash, rule version, result code, latency, and tenant ID.

### Failure modes

| Failure | Detection | Behavior |
|---|---|---|
| Orders Service timeout after 250 ms | checkout client timeout and `validation.timeout` metric | During rollout, fall back to local validation if the flag allows it; otherwise fail checkout with retryable error. |
| Inventory dependency unavailable | dependency health check and violation spike alert | Return `DEPENDENCY_UNAVAILABLE`; checkout treats it as retryable infrastructure failure. |
| Rule-set version mismatch | response header and deployment metric | Alert the owning team; do not mix rule versions within one validation request. |

## 5. Decision Ledger

| ID | Option | Trade-off | Decision |
|---|---|---|---|
| ALT-1 | Keep validation in checkout as a shared library | Lowest network cost, but web, mobile, and batch still drift when versions deploy at different times; rejected because the main failure we are removing is version skew. | Rejected |
| ALT-2 | Validate asynchronously through an order-created event | Removes synchronous latency, but checkout cannot tell the user whether the order is acceptable before payment; rejected because validation is part of the pre-payment decision. | Rejected |
| ALT-3 | Move validation behind a synchronous Orders Service endpoint | Adds one network call and a new availability dependency, but creates one decision point and one traceable contract. | Accepted |

## 6. Cross-Cutting Concerns

- Security and privacy: the endpoint requires the existing service-to-service identity. Validation records store payload hash, not customer payload or payment data.
- Observability: emit `validation.duration`, `validation.result`, `validation.fallback`, and dependency error metrics tagged by cohort, rule-set version, and tenant type. Logs include `validation_id`.
- Performance and scalability: the endpoint must hold the NFR-1 latency budget at 600 requests/s. Inventory lookups use the existing read-through cache with a 5 second TTL.
- Cost: expected added cost is two Orders Service replicas in production; no new datastore or vendor dependency.

## 7. Rollout, Migration, and Rollback

### Rollout

1. Deploy the endpoint dark and replay production-shaped validation payloads in staging for five business days.
2. Enable shadow validation for 100% of checkout attempts without changing behavior; compare results for three days.
3. Enable authoritative validation for internal tenants, then 1%, 10%, 25%, 50%, and 100% of checkout traffic. Hold each step for at least 24 hours except the first two, which can be shorter if dashboards stay clean.
4. Remove the fallback path one full release after 100% rollout if fallback usage stays below 0.05% of attempts.

### Migration

No historical data migration is required. Web and mobile checkout move behind the same feature flag. Batch import keeps its current path and is explicitly out of scope.

### Rollback

Rollback trigger: service-caused checkout failure rate exceeds 0.20% over any 15 minute window, p95 added latency stays above 75 ms for 30 minutes, or one confirmed order passes validation with mismatched rules.

Rollback action: set `orders_validation_authoritative` to `false` for the affected cohort. Checkout immediately returns to the previous local validation path. Already-written validation records remain read-only evidence; no data rollback is required. The release owner can execute the flag change without a deploy.

## 8. Testing and Acceptance

| Requirement | Test or acceptance check |
|---|---|
| FR-1 | Contract tests cover valid, invalid, malformed, and unknown-field payloads against `POST /v2/orders/validate`. |
| FR-2 | End-to-end checkout tests prove user-facing error copy is unchanged for the ten most common validation failures. |
| FR-3 | Integration test follows one `validation_id` from response to checkout attempt log and validation record. |
| NFR-1 | Staging load test at 600 requests/s keeps p95 added latency below 75 ms for three consecutive 20 minute runs. |
| NFR-2 | Canary acceptance compares cohorts after each rollout step; service-caused failure rate must stay below 0.20% over 7 days. |

## 9. Risks and Open Questions

### Risks

| Risk | Impact | Mitigation | Owner |
|---|---|---|---|
| Validation fallback hides recurring service instability | Checkout appears healthy while drift remains | Alert on fallback usage and remove fallback after the stabilization window. | Maya |
| Inventory cache returns stale eligibility | Orders fail later in reservation | Keep TTL at 5 seconds and measure violation spikes after deploys. | Tomás |
| Support cannot connect validation failures to checkout attempts | Longer incident triage | Include `validation_id` in support-facing checkout attempt details before 1% rollout. | Priya |

### Open Questions

| ID | Question | Owner | Due |
|---|---|---|---|
| OQ-1 | Should partner sandbox traffic use the same endpoint before public API scoping starts? | Priya | 2026-02-06 |

## 10. Change Log

| Version | Date | Change | Author |
|---|---|---|---|
| 0.9 | 2026-01-15 | Initial review draft with shadow-validation rollout. | Maya |
| 1.0 | 2026-01-20 | Approved after design review. | Maya |
| 1.2 | 2026-01-24 | Added fallback-removal criterion and support traceability risk. | Maya |
