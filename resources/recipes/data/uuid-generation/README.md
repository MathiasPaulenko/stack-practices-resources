# UUID Generation — Runtime Examples and PostgreSQL Benchmark

Companion code for [UUID Generation](https://stackpractices.com/recipes/uuid-generation/).

The repository has two parts:

1. Small runtime examples for Python, JavaScript, Java, PostgreSQL, ULID, validation, and binary storage.
2. A reproducible PostgreSQL benchmark that measures what happens when the same rows are inserted with random UUIDv4 keys versus ordered UUIDv7 keys.

## Files

- `uuid_generation.py` — UUIDv4, UUIDv7, a Python 3.9–3.13 UUIDv7 fallback, canonical ULID generation, parsing, and 16-byte roundtrip.
- `uuid-generation.js` — native Node UUIDv4/v7 when available, `uuid` fallback, ULID with `ulid`, NanoID, and UUIDv7 timestamp extraction.
- `UuidV7.java` — JDK 26 `UUID.ofEpochMillis()` example.
- `schema.sql` — PostgreSQL 18 `uuidv7()` and pre-18 `gen_random_uuid()` examples.
- `benchmark.py` — PostgreSQL insert/index/WAL benchmark harness.
- `benchmark_results.json` — measured output from the published run.
- `benchmark_console.txt` — console transcript of the published run.
- `benchmark_summary.csv` — per-run dataset used for charts.
- `docker-compose.yml` — PostgreSQL 18 test instance on localhost port 55433.
- `requirements.txt` — pinned Python dependency for the benchmark.
- `test_uuid_generation.py` — stdlib unittest suite.

## Run the small examples

```bash
python uuid_generation.py
python -m unittest test_uuid_generation.py

npm install
node uuid-generation.js
```

`UuidV7.java` requires JDK 26 or later. Older JDKs do not expose UUIDv7 in `java.util.UUID`.

## Reproduce the PostgreSQL benchmark

Requires Docker and Python 3.11+.

```bash
docker compose up -d --wait
python -m venv .venv
source .venv/bin/activate   # .venv\Scripts\activate on Windows PowerShell
pip install -r requirements.txt
python benchmark.py
```

On Windows Git Bash, activate the environment with `source .venv/Scripts/activate`.

The default workload inserts 500,000 rows per run, two runs per treatment in v4/v7/v7/v4 order. Keys are pregenerated in unlogged staging tables before the timed phase, both treatments use the PostgreSQL `uuid` type, and every row carries the same 96-byte payload. The target table is recreated for each run with its primary-key index already present, so index maintenance is part of the measured insert path.

The script records:

- insert elapsed time and rows/second
- PostgreSQL WAL bytes generated during the timed phase
- table and primary-key index size
- B-tree level, leaf pages, average leaf density, and leaf fragmentation from `pgstatindex`

Useful workload overrides:

```bash
UUID_BENCH_ROWS=100000 UUID_BENCH_RUNS=1 python benchmark.py
UUID_BENCH_CHUNK=1000 python benchmark.py
```

The benchmark uses `synchronous_commit = off` inside the test session. That keeps the comparison focused on index maintenance instead of disk flush latency, but it also means the absolute rows/second numbers are not a production capacity estimate. Treat the density, fragmentation, index-size, and WAL relationships as the useful evidence.

Stop and remove the test database volume after the run:

```bash
docker compose down -v
```
