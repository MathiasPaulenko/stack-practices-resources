# Connection Pooling for Databases and HTTP Clients

Companion evidence lab for the StackPractices recipe:
https://stackpractices.com/recipes/connection-pooling/

This repository is not a collection of isolated snippets. It is a reproducible Docker lab that compares direct connections with pooled or reused connections across PostgreSQL, MySQL, Redis, and a local HTTP target.

## What the lab measures

- one connection per operation versus checkout/reuse from a pool;
- distinct backend connection identifiers observed during each run;
- mean and p95 latency, throughput, and operation errors;
- pool-exhaustion behavior in `psycopg_pool`, mysql-connector-python, redis-py, node-postgres, ioredis, urllib3, and undici;
- the difference between urllib3 `pool_block=True` and the unbounded `pool_block=False` mode.

The results are local-container measurements. They show the cost structure clearly, but they are not universal benchmarks for cloud databases or production networks.

## Requirements

- Docker with Docker Compose
- Python 3.12+ only if you want to run the Python clients from the host
- Node.js 22+ only if you want to install and run the Node clients from the host

The main lab path builds Python and Node client images, so local Python/Node installation is optional.

## Run the full lab

```bash
docker compose up -d --wait
python scripts/run_lab.py --operations 240 --concurrency 12 --keep-up
```

`run_lab.py` performs a clean Compose setup, builds the client images, runs 16 direct/pooled measurements, runs the exhaustion demos, and regenerates the evidence files under `results/`.

Use `--skip-node` for a Python-only pass. Omit `--keep-up` to remove the Compose services and volumes when the run ends.

## Run one measurement manually

```bash
docker build -f Dockerfile.python -t connection-pooling-python-client .
docker run --rm --network connection-pooling-lab \
  -v "$PWD/results:/app/results" \
  -e PGHOST=postgres -e PGPORT=5432 \
  -e MYSQL_HOST=mysql -e MYSQL_PORT=3306 \
  -e REDIS_HOST=redis -e REDIS_PORT=6379 \
  -e HTTP_BASE_URL=http://http-target:8000 \
  connection-pooling-python-client \
  python/bench_pool.py --resource postgres --mode pooled --operations 240 --concurrency 12
```

Equivalent Node command:

```bash
docker build -f Dockerfile.node -t connection-pooling-node-client .
docker run --rm --network connection-pooling-lab \
  -v "$PWD/results:/app/results" \
  -e PGHOST=postgres -e PGPORT=5432 \
  -e MYSQL_HOST=mysql -e MYSQL_PORT=3306 \
  -e REDIS_HOST=redis -e REDIS_PORT=6379 \
  -e HTTP_BASE_URL=http://http-target:8000 \
  connection-pooling-node-client \
  src/bench_pool.js --resource postgres --mode pooled --operations 240 --concurrency 12
```

Supported resources are `postgres`, `mysql`, `redis`, and `http`; modes are `direct` and `pooled`.

## Java validation

The Java example uses HikariCP for PostgreSQL and OkHttp for HTTP. It is compiled with Dockerized Maven so no local JDK is required:

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD/java:/workspace" -w /workspace \
  maven:3.9.11-eclipse-temurin-21 \
  mvn -q -DskipTests package
```

The `MSYS_NO_PATHCONV=1` prefix is harmless on Linux/macOS and prevents Git Bash on Windows from rewriting Unix container paths.

The build output is stored in `results/java-build.txt` when run through the maintenance command used for this lab.

## Java execution evidence

The example also runs against the live Compose network. It saturates the HikariCP pool (maximumPoolSize=4, 8 concurrent tasks, `pg_sleep(1s)`) and prints real `HikariPoolMXBean` snapshots while threads queue:

```bash
python scripts/run_java_example.py
```

The output is stored in `results/java-run.txt` and rendered into `results/pooling-java-run*.svg`. Maven dependencies are cached in the `connection-pooling-m2` Docker volume so repeat runs are fast.

## Evidence files

| File | Contents |
| ---- | -------- |
| `results/benchmark-results.jsonl` | Raw machine-readable measurement rows |
| `results/evidence-summary.json` | Normalized dataset with environment, methodology, measurements, and comparisons |
| `results/evidence-summary.md` | Human-readable measurement table |
| `results/python-exhaustion.txt` / `.json` | Python pool-exhaustion and HTTP pool-block experiments |
| `results/node-exhaustion.txt` / `.json` | Node pool-exhaustion and shared-client experiments |
| `results/pooling-measured-impact*.svg` | Data-derived desktop/mobile charts in English and Spanish |
| `results/pooling-terminal-output*.svg` | Terminal-style evidence captures generated from the lab output |
| `results/pooling-connection-churn*.svg` | Server-side `pg_stat_activity` time series during direct vs pooled PostgreSQL runs |
| `results/pooling-http-waterfall*.svg` | Per-request waterfall of six slow requests through a size-two urllib3 pool, `pool_block` true vs false |
| `results/pooling-java-run*.svg` | Terminal-style capture of the real HikariCP saturation run |
| `results/java-run.txt` | Real output of the HikariCP/OkHttp example running against the Compose network |
| `results/java-build.txt` | Dockerized Maven validation log |

## Repository layout

```text
docker-compose.yml       PostgreSQL, MySQL, Redis, and threaded HTTP target
init/                    Database schemas and seed rows
python/                  Python benchmark and exhaustion clients
node/                    Node benchmark and exhaustion clients
java/                    HikariCP + OkHttp compile-validated example
scripts/run_lab.py       Full reproducible lab runner
scripts/build-evidence.py Dataset and SVG generator
scripts/test-evidence.py  Regression checks for generated evidence
http_server.py           Threaded HTTP target exposing connection IDs
```

## Verify the evidence

```bash
python scripts/test-evidence.py
```

The check verifies that all required assets exist, that the eight client/resource comparisons are present, and that pooled runs used fewer distinct backend connections than direct runs.
