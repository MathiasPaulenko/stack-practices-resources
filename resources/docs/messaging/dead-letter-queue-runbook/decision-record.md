# DLQ Decision Record — <incident-id>

## Context

- Broker/object: `<broker>` / `<queue-or-topic>`
- Backlog at triage: `<n>` messages; oldest: `<age>`
- Consumer version at failure: `<version>`
- Consumer version at replay: `<version>`
- Export/snapshot: `<path-or-link>`

## Message groups

| Group | Message ids | Category | Disposition | Why this is safe | Evidence |
| --- | --- | --- | --- | --- | --- |
| A | `<ids>` | `<category>` | `<replay>` | `<fix, idempotency, freshness, ordering>` | `<links/outputs>` |
| B | `<ids>` | `<category>` | `<discard>` | `<why recovery is impossible or harmful>` | `<links/outputs>` |
| C | `<ids>` | `<category>` | `<hold>` | `<what is unknown>` | `<owner/deadline>` |

## Replay authorization

- Approved by: `<name/role>`
- Approval time: `<YYYY-MM-DD HH:mm UTC>`
- Maximum batch size: `<n>`
- Maximum rate: `<messages/second>`
- Canary required: `<yes/no>`
- Stop conditions copied from incident card: `<yes/no>`

## Result

- Canary result: `<pass/fail>`; evidence: `<output>`
- Batch replay result: `<pass/fail>`; evidence: `<output>`
- Messages replayed: `<n>`
- Messages discarded: `<n>`; archive: `<location>`
- Messages held: `<n>`; owner: `<name>`; review deadline: `<time>`
- Final verification: `<depth/lag/downstream check>`

## Follow-up

- Root cause owner: `<team>`
- Preventive action: `<action>`
- Detection improvement: `<alert/query/dashboard>`
- Review completed at: `<YYYY-MM-DD HH:mm UTC>`
