# DLQ Incident Card — <incident-id>

## Scope

- Queue/topic: `<broker>` / `<queue-or-topic>` / `<environment>`
- Alert opened at: `<YYYY-MM-DD HH:mm UTC>`
- Incident owner: `<name>`; backup owner: `<name>`
- Consumer/service owner: `<team>`
- Severity: `<sev1|sev2|sev3>` because `<business impact>`
- Triage timebox: `<minutes>` minutes
- Related deploy/config change: `<release-or-none>`

## Immediate containment

- [ ] Pause or cap automated redrive. Do not delete or bulk-replay before classification.
- [ ] Record current backlog, oldest message age, consumer lag, and downstream health.
- [ ] Inspect a sample without mutating the backlog where the broker permits it.
- [ ] Export or snapshot the backlog before any destructive RabbitMQ/SQS operation.

## Classification

| Group | Count | Failure category | Example message ids | Proposed disposition | Evidence required |
| --- | ---: | --- | --- | --- | --- |
| A | `<n>` | `<category>` | `<ids>` | `<replay/discard/transform/hold>` | `<proof>` |
| B | `<n>` | `<category>` | `<ids>` | `<replay/discard/transform/hold>` | `<proof>` |

## Replay gates

- [ ] Root cause fixed or dependency recovered: `<evidence>`
- [ ] Consumer version/deploy that will process replayed messages: `<version>`
- [ ] Idempotency or deduplication covers the replay window: `<evidence>`
- [ ] Ordering impact accepted for affected keys: `<yes/no/scope>`
- [ ] Messages are still business-relevant: `<evidence>`
- [ ] Replay approver: `<name>` at `<time>`

## Execution record

| Phase | Size/rate | Started | Finished | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| Canary | `<1-5 messages>` | `<time>` | `<time>` | `<pass/fail>` | `<link/output>` |
| Batch 1 | `<n @ rate>` | `<time>` | `<time>` | `<pass/fail>` | `<link/output>` |
| Batch 2 | `<n @ rate>` | `<time>` | `<time>` | `<pass/fail>` | `<link/output>` |

## Stop conditions

Stop replay and return to triage if any of these occur:

- New dead-letter arrivals increase instead of decreasing.
- Downstream error rate, latency, or saturation crosses `<threshold>`.
- A duplicate side effect or ordering violation is observed.
- A message class appears that was not present in the approved classification.

## Closeout

- Final actionable backlog: `<n>`; remaining ids/categories: `<ids>`
- Discarded messages archived at: `<location-or-none>`
- Held messages owner and review deadline: `<owner>`, `<time>`
- Downstream state verified by: `<check>`
- Decision record: `<link>`
- Closed by/at: `<name>`, `<YYYY-MM-DD HH:mm UTC>`
