# NoSQL Database Selection Guide — Companion

Reproducible selection lab for the [NoSQL Database Selection Guide](https://stackpractices.com/guides/nosql-database-selection-guide/) on StackPractices.com.

This repository does not try to prove that one NoSQL engine is universally fastest. It produces a decision file you can inspect: a workload envelope, explicit disqualifiers, access probes against local containers, a versioned cost snapshot, an operational ownership template, and the raw results behind the guide.

## What is included

| Path | Purpose |
|---|---|
| `workload-envelope.blank.yml` | Fill this first for your own workload |
| `workload-envelope.example.yml` | Tenant activity-stream envelope used in the guide |
| `docker-compose.yml` | MongoDB 8.0, DynamoDB Local 3.1.0, Cassandra 5.0, plus the Python runner image |
| `bakeoff/run_access_probes.py` | Seeds deterministic Zipf-distributed tenant events and runs four access probes against all three engines |
| `cost-model/prices.json` | Public pricing snapshot with retrieval date, region, and source URLs |
| `cost-model/calculate_costs.py` | Converts the envelope into request units, fixed infrastructure estimates, and cost crossover points |
| `cost-model/sensitivity.py` | Re-prices the on-demand line changing one input at a time (item size, GSI projection, strong-read fraction, storage) |
| `scripts/generate_charts.py` | Cost crossover charts from `cost-report.json` |
| `scripts/generate_skew_charts.py` | Tenant-skew distribution charts rebuilt from the probe fixture |
| `scripts/generate_sensitivity_charts.py` | Tornado charts from `cost-sensitivity.json` |
| `operational-ownership.template.md` | Matrix for assigning restore, upgrade, failover, hot-partition, repair, access, and billing ownership |
| `decision-record.template.md` | Copyable decision record for the final selection |
| `results/example-decision-record.md` | Filled decision record for the tenant activity-stream example |
| `results/` | Generated JSON, CSV, and SVG outputs from the recorded run |
| `examples/` | Small per-engine API snippets kept as reference material; they are not the selection evidence |

## Quick start

Requirements: Docker Desktop or another Docker runtime with Compose.

```bash
docker compose up -d mongo dynamodb-local cassandra
docker compose --profile runner build runner
docker compose --profile runner run --rm runner bakeoff/run_access_probes.py
docker compose --profile runner run --rm runner cost-model/calculate_costs.py
docker compose --profile runner run --rm runner cost-model/sensitivity.py
docker compose --profile runner run --rm runner scripts/generate_charts.py
docker compose --profile runner run --rm runner scripts/generate_skew_charts.py
docker compose --profile runner run --rm runner scripts/generate_sensitivity_charts.py
```

The first Cassandra startup can take a minute or two. Compose waits for the MongoDB and Cassandra health checks before starting the runner.

The runner writes:

- `results/access-probes.json` — probe summaries, dataset shape, fit evidence, and caveats
- `results/probe-latencies.csv` — raw client-side timings for every probe iteration
- `results/cost-report.json` — cost inputs, breakdowns, sweep points, crossover calculations, and exclusions
- `results/cost-crossover-*.svg` — charts generated from `cost-report.json`, not hand-drawn illustrations
- `results/cost-sensitivity.json` — one-at-a-time input sensitivity of the DynamoDB on-demand model
- `results/cost-sensitivity-*.svg` — tornado charts generated from `cost-sensitivity.json`
- `results/tenant-skew.json` — ranked per-tenant event distribution of the deterministic fixture
- `results/tenant-skew-*.svg` — skew charts rebuilt with the same `build_fixture()` the probes use

## Run it against your own workload

Copy the blank envelope and edit it before running anything:

```bash
cp workload-envelope.blank.yml workload-envelope.mine.yml
```

Then pass it to the cost model:

```bash
docker compose --profile runner run --rm runner cost-model/calculate_costs.py \
  --envelope workload-envelope.mine.yml \
  --output results/cost-report.mine.json
```

The access probe harness currently implements the guide's tenant event workload. Treat it as a reference harness: change the fixture, access probes, and write amplification to match the access patterns in your envelope. Do not use the included numbers as a generic benchmark.

## What the recorded run does show

The recorded fixture uses 500 tenants, 20,000 events, 1.2 KB payloads, and a Zipf exponent of 1.1. The hottest 1% of tenants owns 41.42% of the seeded events. Each probe runs 300 iterations per engine.

The useful comparison is not the small local latency difference. It is the fit evidence:

- MongoDB serves both tenant-time reads and type investigation from indexed document shapes.
- DynamoDB Local serves the same shapes through key design plus a GSI; in the managed service, that index adds storage and write cost.
- Cassandra serves the investigation pattern by writing a second table explicitly, so the probe records two client-visible writes per logical event.

DynamoDB Local does not reproduce AWS latency, throttling, partitions, replication, or failure behavior. MongoDB and Cassandra run as single local containers, so shard routing, repair, compaction pressure, failover, and multi-node behavior are outside the probe.

## Cost model interpretation

`calculate_costs.py` is deliberately conservative and explicit. It excludes labor, taxes, support plans, network egress, and free-tier credits. DynamoDB provisioned output includes two bounds:

PITR is metered on table data plus local secondary indexes. The GSI remains in ordinary storage and write-unit calculations, but not in the PITR meter because the example has no local secondary index.

- average plus 20% headroom, useful when peaks are brief or auto scaling absorbs them;
- peak-sized capacity held for the whole month, useful as an upper bound.

The MongoDB Atlas and Cassandra lines are fixed-sizing estimates. They are not proof that those clusters can carry every point on the write-volume sweep. Re-size them when the envelope changes.

## Cleanup

```bash
docker compose down -v
```

This removes the local containers and their volumes.
