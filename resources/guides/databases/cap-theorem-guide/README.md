# CAP Theorem Consistency Contracts — Companion

Reproducible evidence and copyable artifacts for the [CAP theorem guide](https://stackpractices.com/guides/cap-theorem-guide/) on StackPractices.

The center of this companion is not a product comparison. It is a per-operation consistency contract plus two local partition drills: etcd shows the consensus-side choice, Cassandra shows the available-but-divergent choice. The transcripts, event CSVs, rendered timelines, and source notes used by the guide are versioned under `results/`.

## Layout

| Path | What it contains |
|---|---|
| `contracts/consistency-contract.blank.yml` | Blank per-operation contract to copy before choosing CP, AP, or a database knob. |
| `contracts/*.example.yml` | Filled contracts for payment ledger, inventory reservation, notification feed, session cart, and feature flags. |
| `labs/etcd/` | Three-node etcd 3.5.16 partition drill, read-latency probe, and Compose file. |
| `labs/cassandra/` | Three-node Cassandra 5.0.3 RF=3 partition drill, schema, and Compose file. |
| `examples/postgresql-consistency.core.conf` | Byte-verbatim PostgreSQL core copied inline in the guide. |
| `examples/postgresql.conf` | Annotated synchronous replication example for a primary that prefers blocked commits over unconfirmed replication. |
| `examples/mongo_consistency.core.js` | Byte-verbatim MongoDB core copied inline in the guide. |
| `examples/mongo_consistency.js` | Annotated MongoDB example with write concern, linearizable read concern, and secondary reads correctly separated. |
| `results/` | Captured transcripts, event CSVs, latency measurements, bilingual SVG charts, knob matrix, and incident notes. |
| `scripts/render_partition_timeline.py` | Renders desktop and mobile SVG timelines from the measured event CSVs. |
| `scripts/render_etcd_read_latency.py` | Renders desktop and mobile SVG distribution charts from the measured etcd read-latency summary. |
| `tests/` | Parser, contract, Compose topology, and renderer regression tests. |

## Requirements

- Docker Desktop or another Docker Engine with Compose v2
- Python 3.10+
- PyYAML and pytest for the test suite

The Cassandra lab starts three JVM containers with `MAX_HEAP_SIZE=512M` each. The first run can take several minutes because the nodes bootstrap one at a time to avoid token collisions.

## Run the etcd partition drill

From this directory:

```bash
python labs/etcd/run_etcd_partition.py
```

The script resets only the `cap-etcd-lab` Compose project, isolates `cap-etcd3`, writes through the two-node majority, probes linearizable and serializable reads on the minority, heals the network, and verifies the member catches up. It writes:

```text
results/etcd-partition-YYYYMMDD.txt
results/etcd-partition-events.csv
```

Use `--keep-running` if you want to inspect the cluster afterwards.

## Measure etcd read latency

```bash
python labs/etcd/probe_etcd_read_latency.py
```

The probe resets only the `cap-etcd-lab` Compose project, writes one key, identifies the leader, and runs paired alternating linearizable/serializable reads against all three members through the etcd HTTP JSON gateway. The client runs in a short-lived `python:3.12-slim` container inside `cap_etcdnet` and reuses one keep-alive connection per member, so process startup and `docker exec` overhead do not drown the measurement. It writes:

```text
results/etcd-read-latency-YYYYMMDD.csv
results/etcd-read-latency-YYYYMMDD.json
```

The default is 500 measured samples per mode and member after 30 warmup pairs. Treat the numbers as local Docker evidence about coordination cost, not as a production benchmark.

## Run the Cassandra partition drill

```bash
python labs/cassandra/run_cassandra_partition.py
```

The script resets only the `cap-cassandra-lab` Compose project, creates a single-DC `SimpleStrategy` keyspace with RF=3, isolates `cap-cassandra3`, and waits until that node marks both peers down. It then writes the same key at `ONE` on both sides, reads both versions, probes `QUORUM` on a separate key, heals the network, runs `nodetool repair`, and checks convergence. It writes:

```text
results/cassandra-partition-YYYYMMDD.txt
results/cassandra-partition-events.csv
```

The harness uses explicit write timestamps so the last-write-wins survivor is inspectable. That is a laboratory control, not a recommendation for application writes. Also note that a Cassandra write timeout is not proof of rollback; the quorum probe deliberately uses a separate key so a locally landed timed-out write cannot contaminate the divergence key.

## Regenerate the timeline

```bash
python scripts/render_partition_timeline.py
```

This reads `results/etcd-partition-events.csv` and `results/cassandra-partition-events.csv` and writes four SVGs:

```text
results/cap-partition-timeline.svg
results/cap-partition-timeline.es.svg
results/cap-partition-timeline-mobile.svg
results/cap-partition-timeline-mobile.es.svg
```

The SVGs are data visualizations, not conceptual diagrams. If the drills change, regenerate them instead of editing the SVG by hand.

## Regenerate the latency chart

```bash
python scripts/render_etcd_read_latency.py
```

This reads the newest `results/etcd-read-latency-*.json` and writes four SVGs:

```text
results/cap-etcd-read-latency.svg
results/cap-etcd-read-latency.es.svg
results/cap-etcd-read-latency-mobile.svg
results/cap-etcd-read-latency-mobile.es.svg
```

## Run the tests

```bash
python -m pytest tests/
```

The tests cover the parsers, the cqlsh error detection, the Cassandra bootstrap ordering, the contract evidence references, the byte-verbatim example cores, the latency statistics, and the bilingual renderers. They do not start Docker; the drill and probe scripts are the integration harnesses.

## Caveats

- This is local Docker evidence, not a cloud benchmark and not a substitute for Jepsen-style linearizability testing.
- `docker network disconnect` creates a full cut. It does not model asymmetric packet loss, latency, flapping links, or partial service failure.
- Cassandra repair in this tiny dataset can complete in under a second. Do not use that duration as a production repair estimate.
- The knob matrix marks rows as `lab-verified` or `docs-verified`. Treat documentation-only rows as exactly that: checked against primary documentation, not exercised here.
