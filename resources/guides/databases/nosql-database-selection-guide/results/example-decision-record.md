# NoSQL selection decision record — tenant activity stream example

- Decision date: 2026-12-15
- Owner: example platform team
- Workload envelope file/commit: `workload-envelope.example.yml`
- Evidence run ID/date: `results/access-probes.json`, generated 2026-12-15T05:44:52Z
- Pricing snapshot date: 2026-12-15

## Hard constraints

| Constraint | Required value | Evidence/source |
|---|---|---|
| Atomicity boundary | Single tenant partition/item | `workload-envelope.example.yml` |
| Consistency | Strong only for tenant configuration reads; event reads may be eventual | `workload-envelope.example.yml` |
| Query shape | Dominant key-exact tenant paths; investigation by tenant/type is 1% of traffic | `workload-envelope.example.yml` |
| Geography/residency | One writer region and one reader region in the example | `workload-envelope.example.yml` |
| Operating model | Team cannot own Cassandra-style repair and compaction | `workload-envelope.example.yml` |
| Budget | USD 1,000/month infrastructure ceiling before labor and egress | `workload-envelope.example.yml` |
| Exit requirement | Exportable event stream; migration downtime no more than 30 minutes | `workload-envelope.example.yml` |

## Elimination before scoring

| Candidate | Survives? | Binding reason |
|---|---:|---|
| PostgreSQL/relational baseline | No, in this example | Product constraint requires horizontal, partition-local write growth without application-managed sharding |
| MongoDB | Yes | Partition-scoped writes and tenant/type reads fit indexed document shapes; Atlas reduces part of operations |
| DynamoDB | Yes | Dominant paths are key-exact; strong reads stay on the base table; investigation fits a compact GSI |
| Cassandra | No | Team cannot own repair, compaction, node replacement, and multi-node operations |
| Redis | No | Durable tenant activity and 200 GB steady-state storage do not fit in-memory primary storage |
| Neo4j | No | Dominant paths are partition lookups, not graph traversals |

## Evidence reviewed

| Evidence | File/output | Caveat |
|---|---|---|
| Access probes | `results/access-probes.json`, `results/probe-latencies.csv` | Single-node local containers; not production or managed-cloud latency |
| Cost model | `results/cost-report.json` | Prices are a us-east-1 snapshot and exclude labor, support, egress, taxes, and free-tier credits |
| Failure/operations review | `operational-ownership.template.md` filled during selection | Ownership classification, not a multi-node failover certification |
| Migration/exit review | Decision record notes below | Key/index meaning is provider-specific even when JSON export is possible |

## Weighted comparison after elimination

| Criterion | Weight | DynamoDB | MongoDB Atlas |
|---|---:|---:|---:|
| Dominant access fit | 35 | 5 | 4 |
| Evolving query flexibility | 15 | 3 | 5 |
| Operations ownership | 25 | 5 | 4 |
| Cost at target scale | 15 | 4 | 4 |
| Exit/migration risk | 10 | 3 | 4 |

## Decision

Chosen candidate: DynamoDB, starting in on-demand mode while traffic shape is validated.

Rejected candidates and reasons: self-hosted Cassandra because repair and compaction have no owner; MongoDB Atlas because the dominant access paths are stable and key-exact, making DynamoDB's lower operations burden more valuable than document/query flexibility for this workload.

Reversible? What is the exit cost? Reversible, but not cheap. Key design, GSIs, consistency behavior, and latency/cost tuning are provider-specific even though items can be exported.

Assumptions that must be re-measured: investigation payload requirements, hot-key behavior after key redesign, peak predictability after four weeks, and the 12-month write forecast.

Review date: 2027-01-15 or earlier if investigation queries expand, hot-key throttling survives key redesign, or projected writes cross roughly 600 million per month under the same sizing assumptions.
