# NoSQL Modeling Decision Record

## Access pattern

- Name:
- Query shape:
- Frequency / priority:
- Cardinality and growth:
- Payload size:
- Read/write ratio:
- Latency target:
- Staleness tolerance:

## Physical model

- Engine and collection/table/keyspace:
- Partition / shard / primary key:
- Sort, clustering, or secondary indexes:
- Embedded fields and why they are bounded:
- Referenced fields and why they stay separate:

## Redundancy ownership

- Denormalized fields:
- Source of truth:
- Sync mechanism (same write / outbox / stream / periodic recompute):
- Drift detection:

## Failure envelope

- Hard limits:
- Operational heuristics:
- Hot-key or unbounded-growth risk:
- Migration trigger:
- Rollback or escape path:
