# NoSQL Data Modeling Lab

Companion for [NoSQL Data Modeling Patterns and Schema Design](https://stackpractices.com/guides/nosql-patterns-guide/).

The lab starts with one order-processing workload and asks a more useful question than "which database is best?": what physical shape does each access pattern need, and where does that shape stop being cheap?

## What is included

- `access-pattern-ledger.json` — the five access patterns that drive every model.
- `schemas/` — physical modeling artifacts for MongoDB, Cassandra, DynamoDB, and Neo4j.
- `scripts/measure_mongo_embedding.py` — compares embedded order-event writes with referenced-event writes in MongoDB.
- `scripts/measure_mongo_read_shapes.py` — compares full-history and recent-history reads in both MongoDB models.
- `scripts/measure_redis_memory.py` — compares two Redis reservation-key layouts with `MEMORY USAGE`.
- `scripts/capture_cassandra_evidence.py` — captures real `cqlsh` output for the bounded query and the rejected partition-key range.
- `scripts/seed_neo4j_fraud_graph.py` — seeds the deterministic fraud-neighborhood graph and records the bounded traversal output.
- `scripts/render_cassandra_cqlsh_gif.py` — renders the captured Cassandra transcript as a bilingual terminal replay GIF.
- `scripts/optimize_visual_evidence.py` — crops and compresses the captured Redis Insight and Neo4j Browser evidence.
- `scripts/migrate_embedded_events.py` — small reference migration from embedded events to a referenced collection.
- `results/` — measured JSON data, raw transcripts, captured UI evidence, and generated SVG/GIF assets.
- `decision-record-template.md` — the exportable decision record used in the guide.

Cassandra, DynamoDB Local, and Neo4j services are present in `docker-compose.yml` under the `schema-lab` profile so their schema artifacts can be tried locally. Redis Insight is under the `visual-evidence` profile. The measured timing experiments use only MongoDB and Redis; the Cassandra and Neo4j evidence captures use the optional schema-lab services.

## Run it

Requirements: Docker, Docker Compose, and Python 3.11+.

```bash
python -m pip install -r requirements.txt
docker compose up -d mongo redis
python scripts/run_measurements.py
```

The scripts write fresh results into `results/` and regenerate desktop/mobile SVG charts in English and Spanish.

To capture the Cassandra evidence as well:

```bash
docker compose --profile schema-lab up -d cassandra neo4j
python scripts/capture_cassandra_evidence.py
python scripts/seed_neo4j_fraud_graph.py
python scripts/render_cassandra_cqlsh_gif.py
python scripts/generate_charts.py
```

The Cassandra capture seeds deterministic rows, writes `results/cassandra-query-validation.json`, keeps the raw terminal output in `results/cassandra-query-validation.txt`, and renders both terminal-style SVG evidence and the bilingual replay GIF. The Neo4j seed writes `results/neo4j-fraud-graph-evidence.*`; the checked-in Neo4j Browser capture uses that graph with a `RETURN path` variant so the topology is visible.

For the Redis UI evidence, start Redis Insight, rerun the memory seeder, and connect the UI to `redis://default@host.docker.internal:6379/15`. The checked-in capture filters `cart:*:00000` so Redis itself reports the two per-key sizes:

```bash
docker compose --profile visual-evidence up -d redis-insight
python scripts/measure_redis_memory.py
# open http://localhost:5540
```

After replacing the raw PNGs in `results/`, run `python scripts/optimize_visual_evidence.py` to regenerate the published WebP crops.

## What the included run measured

Environment: local Docker Desktop on Windows, MongoDB 8.0, Redis 8.2, Python drivers, 15 repetitions per timing. These numbers are evidence for a design trade-off in this harness, not vendor benchmarks.

| Access-pattern decision | Observation in this run |
|---|---:|
| MongoDB embedded events, 10 events per order | 1,778 document bytes; median update 0.752 ms |
| MongoDB embedded events, 2,500 events per order | 368,622 document bytes; median update 2.099 ms |
| MongoDB referenced events, 2,500 events | median insert + counter update 1.283 ms |
| MongoDB embedded read, 2,500 events | median full read 1.882 ms; `$slice` last 20 read 0.839 ms |
| MongoDB referenced read, 2,500 events | median full history read 5.399 ms; last 20 read 1.095 ms |
| Cassandra order-history query | bounded query returned 3 seeded rows; `day >=` was rejected without `ALLOW FILTERING` |
| Neo4j fraud-neighborhood probe | bounded traversal returned the seeded address, device, two customers, and payment instrument |
| Redis cart as one JSON string | mean 304 bytes per key |
| Redis cart as hash with nested items JSON | mean 616 bytes per key |

The MongoDB crossover is the useful part: at small event counts the embedded write was cheaper because it was one update. As the array grew, appending to it became more expensive than doing the referenced model's two writes. The read experiment adds the other half of the trade-off: full referenced history became expensive as it reassembled more events, while bounded recent-event reads stayed comparatively flat. Cassandra supplies a different kind of evidence: the database itself rejects a range over the partition-key `day` unless the client explicitly accepts filtering. Redis shows the opposite memory trap: a hash is not automatically memory-efficient when field and object overhead exceed the saving.

## Reproduce carefully

Run the suite more than once before quoting numbers. Local Docker timing is sensitive to host load, filesystem behavior, and driver batching. Keep the JSON output with the chart so readers can inspect the methodology instead of trusting a bare chart.
