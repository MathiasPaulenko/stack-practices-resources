# NoSQL Data Modeling Lab

Companion for [NoSQL Data Modeling Patterns and Schema Design](https://stackpractices.com/guides/nosql-patterns-guide/).

The lab starts with one order-processing workload and asks a more useful question than "which database is best?": what physical shape does each access pattern need, and where does that shape stop being cheap?

## What is included

- `access-pattern-ledger.json` — the five access patterns that drive every model.
- `schemas/` — physical modeling artifacts for MongoDB, Cassandra, DynamoDB, and Neo4j.
- `scripts/measure_mongo_embedding.py` — compares embedded order events with referenced events in MongoDB.
- `scripts/measure_redis_memory.py` — compares two Redis reservation-key layouts with `MEMORY USAGE`.
- `scripts/migrate_embedded_events.py` — small reference migration from embedded events to a referenced collection.
- `results/` — measured JSON data and generated SVG charts.
- `decision-record-template.md` — the exportable decision record used in the guide.

Cassandra, DynamoDB Local, and Neo4j services are present in `docker-compose.yml` under the `schema-lab` profile so their schema artifacts can be tried locally. The measured experiment uses only MongoDB and Redis.

## Run it

Requirements: Docker, Docker Compose, and Python 3.11+.

```bash
python -m pip install -r requirements.txt
docker compose up -d mongo redis
python scripts/run_measurements.py
```

The scripts write fresh results into `results/` and regenerate desktop/mobile SVG charts in English and Spanish.

## What the included run measured

Environment: local Docker Desktop on Windows, MongoDB 8.0, Redis 8.2, Python drivers, 15 repetitions per timing. These numbers are evidence for a design trade-off in this harness, not vendor benchmarks.

| Access-pattern decision | Observation in this run |
|---|---:|
| MongoDB embedded events, 10 events per order | 1,778 document bytes; median update 0.719 ms |
| MongoDB embedded events, 2,500 events per order | 368,622 document bytes; median update 1.603 ms |
| MongoDB referenced events, 2,500 events | median insert + counter update 1.294 ms |
| Redis cart as one JSON string | mean 304 bytes per key |
| Redis cart as hash with nested items JSON | mean 616 bytes per key |

The MongoDB crossover is the useful part: at small event counts the embedded write was cheaper because it was one update. As the array grew, appending to it became more expensive than doing the referenced model's two writes. Redis shows the opposite trap: a hash is not automatically memory-efficient when field and object overhead exceed the saving.

## Reproduce carefully

Run the suite more than once before quoting numbers. Local Docker timing is sensitive to host load, filesystem behavior, and driver batching. Keep the JSON output with the chart so readers can inspect the methodology instead of trusting a bare chart.
