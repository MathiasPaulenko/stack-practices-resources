# NoSQL selection decision record

- Decision date:
- Owner:
- Workload envelope file/commit:
- Evidence run ID/date:
- Pricing snapshot date:

## Hard constraints

| Constraint | Required value | Evidence/source |
|---|---|---|
| Atomicity boundary |  |  |
| Consistency |  |  |
| Query shape |  |  |
| Geography/residency |  |  |
| Operating model |  |  |
| Budget |  |  |
| Exit requirement |  |  |

## Elimination before scoring

| Candidate | Survives? | Binding reason |
|---|---:|---|
| PostgreSQL/relational baseline |  |  |
| MongoDB |  |  |
| DynamoDB |  |  |
| Cassandra |  |  |
| Redis |  |  |
| Neo4j |  |  |

## Evidence reviewed

| Evidence | File/output | Caveat |
|---|---|---|
| Access probes |  |  |
| Cost model |  |  |
| Failure/operations review |  |  |
| Migration/exit review |  |  |

## Weighted comparison after elimination

| Criterion | Weight | Candidate A | Candidate B |
|---|---:|---:|---:|
| Access-pattern fit |  |  |  |
| Correctness fit |  |  |  |
| Operations ownership |  |  |  |
| Cost at target scale |  |  |  |
| Exit/migration risk |  |  |  |

## Decision

Chosen candidate:

Rejected candidates and reasons:

Reversible? What is the exit cost?

Assumptions that must be re-measured:

Review date:
