# Redis in Production — Measured Operations Lab

Runnable companion for [Complete Guide to Redis in Production](https://stackpractices.com/guides/complete-guide-redis-production/).

The lab turns production advice into failure drills. It starts real Redis 8.2.0 containers, writes timestamped probe data, kills primaries, fills memory, snapshots under load, restores backups, and records what the client actually saw. The numbers are not universal SLOs; they are reproducible measurements from Docker Desktop on Windows, useful for understanding shape and order of magnitude before you repeat the drills in your own environment.

Current checked-in run, measured 2026-12-22 with Docker Server 29.10.1:

| Drill | Result |
|---|---|
| Crash persistence | No persistence lost 100/100 probe writes. RDB lost exactly the 50 writes after its mid-run snapshot in 3/3 runs. AOF and RDB+AOF recovered 100/100 after `docker kill`. |
| Sentinel failover | Mean client-visible write outage: 2.37s with `down-after` 1s, 6.05s with 5s, 10.91s with 10s. One of the nine runs produced an ambiguous write. A hardcoded-primary control client failed every later write. |
| Eviction pressure | With 12mb `maxmemory` and 12,000 attempted 1KB writes, `allkeys-lru` evicted 3,132 keys including the canary; `allkeys-lfu` evicted 3,150 but kept the hot canary; `noeviction` accepted 8,873 writes and then returned `OOM command not allowed`. |
| BGSAVE under writes | Fork time rose from 4.394ms at 256MB payload to 9.933ms at 768MB. Maximum individual write latency during the snapshot was 4.984ms and 10.887ms respectively. |
| Serialization memory | For the medium object shape, JSON cost 255.53 bytes/object, MessagePack 207.55, and Redis hash 255.68 in clean containers. |
| Restore drill | A `dump.rdb` copied into a clean container restored 1,000/1,000 keys with a matching SHA-256 dataset checksum. |
| Cluster slot failure | In a 3-master/3-replica cluster, the replica was promoted 4.64s after its master was killed and the slot accepted writes. Killing the promoted replica too put the cluster in `fail`; the same write returned `CLUSTERDOWN The cluster is down`. |

The AOF result needs the same caveat given in the guide: this drill kills the Redis process, not the host kernel. Once Redis has written the command to the operating system, a process-only crash can be kinder than the one-second `appendfsync everysec` worst case. That worst case still matters for power loss, VM death, or kernel failure.

## Files

| File | Purpose |
|---|---|
| `docker-compose.yml` | Sentinel topology: one primary, two replicas, three Sentinels, and an in-network probe container |
| `scripts/redis_lab.py` | Main experiment runner for crash persistence, Sentinel failover, memory serialization, BGSAVE latency, eviction pressure, and restore verification |
| `scripts/sentinel_probe.py` | Dependency-free RESP probe that classifies Sentinel-aware and hardcoded-client writes as `ok`, `rejected`, or `ambiguous` |
| `scripts/cluster_drill.py` | Builds a six-node Redis Cluster, kills one master, verifies promotion, then kills the promoted replica and records slot availability |
| `scripts/capacity_plan.py` | Worked capacity calculation derived from measured bytes/object |
| `scripts/render_charts.py` | Generates the localized desktop/mobile SVG charts from the checked-in JSON dataset |
| `scripts/run_evidence.py` | Runs the complete evidence pipeline in order |
| `redis-prod.conf` | Production baseline template with ACL-first security notes, persistence, replication safety, memory, and lazyfree settings |
| `sentinel.conf` | Sentinel template for a three-process quorum deployment |
| `monitor.sh` | Health snapshot: memory, pressure, replication, slow commands, `LATENCY DOCTOR`, and `MEMORY DOCTOR` |
| `backup.sh` | Replica-side BGSAVE/copy/archive pattern with checksum; uses `aws s3 cp` only for the optional S3 archive step |
| `tests/test_lab.py` | Regression tests for RESP encoding, failover analysis, raw-evidence consistency, object shapes, cluster parsing, and SVG rendering |
| `results/` | Checked-in JSON/CSV datasets, raw failover and write-survival logs, drill transcripts, capacity example, and SVG charts, including the client failover timeline and persistence survival matrix |

## Run

Requirements: Docker, Python 3.13+, and enough free memory for the 768MB BGSAVE arm.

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
python scripts/redis_lab.py persistence --persistence-runs 3
python scripts/redis_lab.py failover --failover-runs 3
python scripts/redis_lab.py memory
python scripts/redis_lab.py bgsave
python scripts/redis_lab.py eviction
python scripts/redis_lab.py restore
python scripts/cluster_drill.py
python scripts/capacity_plan.py
python scripts/render_charts.py
```

`redis_lab.py all` runs the six main drills but intentionally leaves the slower cluster drill to `cluster_drill.py`. `run_evidence.py` runs both, then rebuilds the capacity example and charts.

## Measurement caveats

- Docker Desktop networking and the Windows/Linux VM inflate latency. Compare phases inside each run; do not copy these milliseconds into a production SLO.
- The persistence drill uses `docker kill`, so it proves process-crash behavior, not host power loss.
- The RDB arm snapshots synchronously after write 50. The expected survivors are writes 0–49; that is the point-in-time nature of RDB made visible.
- Memory numbers come from clean containers and 1,500 objects per arm. They include Redis key overhead and allocator behavior, which is why they are useful for capacity planning but not a pure serialization-format benchmark.
- The copy-on-write headroom in `capacity_plan.py` is a conservative worst case equal to the dataset size. Real CoW depends on how much memory is dirtied while the child snapshot runs.
- The Sentinel and Cluster drills wait for initial replica synchronization before killing the master because a replica that has not caught up is not a valid failover target. In the Sentinel drill every Sentinel must also report two synchronized replicas with healthy links; failover leaders are elected across the Sentinel set, so checking one observer is racy. Redis Cluster failover time also depends on `cluster-node-timeout`, replication freshness, and `cluster-replica-validity-factor`.
