# Kafka in Production — Measured Operations Lab

Runnable companion for [Complete Guide to Kafka in Production](https://stackpractices.com/guides/complete-guide-kafka-production/).

The lab turns Kafka operations advice into failure drills. It starts a three-node KRaft cluster with Apache Kafka 4.4.0, writes timestamped probe records, kills brokers and controllers, pauses replicas, forces consumer-group rebalances, reassigns partitions, applies a producer quota, verifies SASL/ACL boundaries, and records what the client actually saw. The numbers are not universal SLOs; they are reproducible measurements from Docker Desktop on Windows, useful for understanding shape and order of magnitude before you repeat the drills in your own environment.

Current checked-in run, measured 2026-12-23 with Docker Server 29.10.1:

| Drill | Result |
|---|---|
| Broker failover | In three runs, the first post-kill ack on an affected partition arrived 8.66–11.30s after `docker kill`; the worst per-partition ack window was 9.40–11.94s. With `acks=all`, idempotence, and a 20s delivery timeout there were zero failed deliveries and zero producer backpressure events. |
| Durability matrix | On an RF=2 partition with the follower paused, `acks=1` acknowledged 20/20 critical writes and all 20 were silently lost after the leader was killed. With `acks=all` plus `min.insync.replicas=2`, all 20 writes failed visibly as timed out and zero were silently lost. |
| Rebalance comparison | When a third member joined a 12-partition group, the classic protocol revoked 100% of assigned partitions in both rounds. The KIP-848 consumer protocol revoked 33%. Mean post-revoke group-wide consumption gap: 119.38ms classic versus 25.09ms consumer; the one-second baseline gaps were 23.07ms and 16.70ms. |
| Controller failover | After killing the active controller, an admin `create topic` call was accepted after 17.26s. Data-plane writes on surviving brokers kept working: 1,151 writes, zero failures, p99 latency 25.92ms. |
| Partition reassignment | Moving a 101MB RF=2 topic without a throttle took 2.88s and pushed write p99 from 41.45ms to 1,323.65ms. The same move with a 10MB/s broker throttle took 6.71s but kept write p99 at 471.23ms. Zero deliveries failed. |
| Noisy-neighbor quota | A noisy producer writing 16KiB records fell from 665.49 to 524.84 ack/s after a 2MiB/s `producer_byte_rate` quota and its p99 rose from 19.64ms to 791.19ms. The baseline client's p99 also rose during the drain period, from 31.63ms to 63.74ms: quota protects the broker by delaying work, not by making queued load disappear. |
| Security verification | A single-node SASL/ACL drill passed 10/10 checks: plaintext clients received no usable metadata, a wrong password failed authentication, valid users without ACLs received `TopicAuthorizationException`, topic write access alone did not authorize the consumer group, and the authorized identity produced and consumed exactly after the least-privilege ACLs were added. |
| Capacity worked example | For 20,000 events/s at 900 bytes average, RF=3, 7 days retention, compression ratio 0.35, read fan-out 3, and 30% headroom, the calculator estimates 2,421.89GiB per broker across six brokers and 36.05MiB/s total network throughput. |

The quota result needs one operational caveat: Kafka client quotas are enforced per broker. A byte rate that looks small in a single-broker mental model can aggregate across brokers when partitions are spread out, and already queued producer work keeps draining after the quota is removed or changed. Measure the shape in your topology before treating a number as a tenant-wide cap.

## Files

| File | Purpose |
|---|---|
| `docker-compose.yml` | Three combined broker/controller KRaft nodes with correct internal and localhost listeners, RF=3 defaults, and `min.insync.replicas=2` |
| `scripts/kafka_lab.py` | Main experiment runner for broker failover, durability semantics, rebalances, reassignment, quotas, controller failover, and smoke checks |
| `scripts/rebalance_member.py` | Consumer-group member subprocess that logs assignments, revocations, callbacks, and consumed records for the rebalance drill |
| `scripts/capacity_plan.py` | Worked capacity calculation for retention, replication, compression, read fan-out, and operational headroom |
| `scripts/render_charts.py` | Generates the localized desktop/mobile SVG charts from the checked-in JSON dataset |
| `scripts/security_verification.py` | Generates throwaway local credentials, starts the SASL/ACL verification node, and records positive and negative authentication/authorization checks |
| `security/docker-compose.yml` | Single combined KRaft node used only for the local SASL/PLAIN and StandardAuthorizer verification drill |
| `dr/docker-compose.yml` and `dr/mm2.properties` | Two single-node KRaft clusters plus dedicated MirrorMaker 2 for disaster-recovery replication experiments |
| `scripts/run_evidence.py` | Runs the complete evidence pipeline in order |
| `config/server-production.properties` | Annotated production baseline for listeners, replication, durability, retention, quotas, and controlled shutdown |
| `config/producer-tuning.py` | Runnable producer smoke test using the durability-first settings discussed in the guide |
| `config/consumer-tuning.py` | Runnable manual-commit consumer smoke test using an ephemeral group and earliest reset |
| `scripts/create-topics.sh` | Creates example topics with explicit partition, replication, retention, and cleanup settings |
| `scripts/check-health.sh` | Health snapshot for broker endpoints, under-replicated partitions, ISR, controller, consumer groups, and log directories |
| `tests/test_lab.py` | Regression tests for raw-evidence consistency, failover analysis, rebalance analysis, capacity calculations, and SVG rendering |
| `results/` | Checked-in JSON/CSV datasets, raw probe logs, drill transcripts, capacity example, and localized SVG charts |

## Run

Requirements: Docker, Python 3.12-3.14, and enough free memory for three Kafka containers. Python 3.15 is not supported by the pinned confluent-kafka 2.12.2 wheel yet. The complete evidence pipeline restarts containers many times and can take tens of minutes.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

python -m pytest tests -q
python scripts/run_evidence.py
```

To run one drill instead of the full pipeline:

```bash
python scripts/kafka_lab.py smoke
python scripts/kafka_lab.py failover --failover-runs 3
python scripts/kafka_lab.py durability
python scripts/kafka_lab.py rebalance
python scripts/kafka_lab.py reassignment
python scripts/kafka_lab.py quota
python scripts/kafka_lab.py controller
python scripts/security_verification.py
python scripts/capacity_plan.py
python scripts/render_charts.py
```

To start only the MirrorMaker replication topology:

```bash
docker compose -p kafka-dr-lab -f dr/docker-compose.yml up -d
```

Cleanup:

```bash
python scripts/kafka_lab.py down   # stop containers
python scripts/kafka_lab.py clean  # also remove volumes
docker compose -p kafka-security-lab -f security/docker-compose.yml down -v
docker compose -p kafka-dr-lab -f dr/docker-compose.yml down -v
```

## Measurement caveats

- Docker Desktop networking and the Windows/Linux VM inflate latency. Compare phases inside each run; do not copy these milliseconds into a production SLO.
- The broker and controller drills use `docker kill`, so they prove process/container failure behavior, not host power loss or a network partition.
- The failover probe uses a 20s delivery timeout. A shorter timeout can convert the same leader-election window into visible delivery failures; that is a client contract decision, not a Kafka defect.
- The durability drill uses an RF=2 partition so one paused follower can isolate the difference between leader acknowledgement and ISR acknowledgement. RF=3 with `min.insync.replicas=2` is the stronger production baseline.
- The rebalance comparison uses two rounds per protocol. It is large enough to show the revocation-shape difference, not large enough to publish percentile claims.
- Reassignment numbers depend on payload size, partition count, disk cache, and Docker networking. Use the ratio between throttled and unthrottled runs, not the absolute 2.88s or 6.71s.
- The security drill intentionally uses SASL/PLAIN over PLAINTEXT on localhost so authentication and authorization can be tested without certificate machinery. It verifies mechanism and ACL behavior only; production transport still needs TLS, secret management, and usually a stronger SASL mechanism or mTLS.
- The DR topology uses single-node source and target clusters to isolate MirrorMaker replication and cutover mechanics. It is not broker-HA evidence.
- The capacity calculator is deterministic arithmetic, not a load test. Validate it against production traffic, compression ratio, index overhead, and repair headroom.
