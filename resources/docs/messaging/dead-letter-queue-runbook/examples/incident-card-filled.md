# DLQ Incident Card — DLQ-2026-12-26-drill

## Scope

- Queue/topic: RabbitMQ `runbook.orders.dlq`, Kafka `runbook-orders-dlq`, SQS `runbook-orders-dlq` / local Docker drill
- Alert opened at: drill start
- Incident owner: on-call messaging engineer; backup owner: service owner
- Consumer/service owner: orders team
- Severity: sev3 because the backlog is controlled and no live traffic is blocked
- Triage timebox: 30 minutes
- Related deploy/config change: consumer fix `orders-consumer-2.4.1`

## Immediate containment

- [x] Pause or cap automated redrive. Do not delete or bulk-replay before classification.
- [x] Record current backlog, oldest message age, consumer lag, and downstream health.
- [x] Inspect a sample without mutating the backlog where the broker permits it.
- [x] Export or snapshot the backlog before any destructive RabbitMQ/SQS operation.

## Classification

| Group | Count | Failure category | Example message ids | Proposed disposition | Evidence required |
| --- | ---: | --- | --- | --- | --- |
| A | 1 | transient_outage | ord-1001 | replay | payments API health check passed |
| B | 1 | schema_mismatch_fixed | ord-1002 | replay | orders-consumer-2.4.1 deployed |
| C | 1 | poison_payload | ord-1003 | discard | producer contract violation linked |
| D | 1 | superseded_event | ord-1004 | discard | newer event evt-9918 recorded |
| E | 1 | business_rejection | ord-1005 | discard | fraud rejection accepted by owner |
| F | 1 | duplicate_risk | ord-1006 | hold | provider capture state unknown |

## Replay gates

- [x] Root cause fixed or dependency recovered: drill fixture marks outage recovered and schema fix deployed
- [x] Consumer version/deploy that will process replayed messages: orders-consumer-2.4.1
- [x] Idempotency or deduplication covers the replay window: drill consumer keys by order id
- [x] Ordering impact accepted for affected keys: yes; one message per key in this drill
- [x] Messages are still business-relevant: ord-1001 and ord-1002 only
- [x] Replay approver: service owner

## Execution record

| Phase | Size/rate | Started | Finished | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| Canary | 1 message @ 5 msg/s max | drill | drill | pass | results/run-events.jsonl |
| Batch 1 | 1 message @ 5 msg/s max | drill | drill | pass | results/run-events.jsonl |

## Stop conditions

Stop replay and return to triage if any of these occur:

- New dead-letter arrivals increase instead of decreasing.
- Downstream error rate, latency, or saturation crosses the approved threshold.
- A duplicate side effect or ordering violation is observed.
- A message class appears that was not present in the approved classification.

## Closeout

- Final actionable backlog: 1; remaining ids/categories: ord-1006 / duplicate_risk
- Discarded messages archived at: exports/
- Held messages owner and review deadline: payments owner, next business day
- Downstream state verified by: source queue/topic contains ord-1001 and ord-1002
- Decision record: examples/decision-record-filled.md
- Closed by/at: drill harness, measurement date in results/run-summary.json
