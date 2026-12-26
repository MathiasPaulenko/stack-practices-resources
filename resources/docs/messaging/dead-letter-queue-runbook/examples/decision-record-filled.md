# DLQ Decision Record — DLQ-2026-12-26-drill

## Context

- Broker/object: RabbitMQ `runbook.orders.dlq`; Kafka `runbook-orders-dlq`; SQS `runbook-orders-dlq`
- Backlog at triage: 6 messages per broker; oldest: drill fixture age
- Consumer version at failure: orders-consumer-2.3.9 / payments-consumer-3.1.2
- Consumer version at replay: orders-consumer-2.4.1
- Export/snapshot: exports/rabbitmq-backlog.jsonl, exports/sqs-backlog.jsonl, exports/kafka-backlog.jsonl

## Message groups

| Group | Message ids | Category | Disposition | Why this is safe | Evidence |
| --- | --- | --- | --- | --- | --- |
| A | ord-1001 | transient_outage | replay | Dependency recovered; idempotency key is order id | payments health check in drill assumptions |
| B | ord-1002 | schema_mismatch_fixed | replay | Fixed consumer is deployed before replay | orders-consumer-2.4.1 |
| C | ord-1003 | poison_payload | discard | Producer contract violation cannot be repaired by consumer replay | fixture error metadata |
| D | ord-1004 | superseded_event | discard | evt-9918 already applied newer inventory state | fixture superseded_by field |
| E | ord-1005 | business_rejection | discard | Fraud decision is a business outcome, not a transport failure | fixture error metadata |
| F | ord-1006 | duplicate_risk | hold | Provider capture state is unknown; replay may double-charge | payments owner review required |

## Replay authorization

- Approved by: service owner
- Approval time: drill start
- Maximum batch size: 1 after canary in this small drill
- Maximum rate: 5 messages/second
- Canary required: yes
- Stop conditions copied from incident card: yes

## Result

- Canary result: pass; evidence: results/run-events.jsonl
- Batch replay result: pass; evidence: results/run-events.jsonl
- Messages replayed: 2
- Messages discarded: 3; archive: exports/
- Messages held: 1; owner: payments owner; review deadline: next business day
- Final verification: RabbitMQ/SQS DLQ depth 1; Kafka replay lag 1; source queue/topic contains 2 replayed messages

## Follow-up

- Root cause owner: orders team and payments team
- Preventive action: validate producer contract before publish; check provider state before replaying capture requests
- Detection improvement: alert on actionable backlog and oldest message age, not raw retained offset
- Review completed at: drill end
