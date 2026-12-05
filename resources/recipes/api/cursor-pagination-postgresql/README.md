# Cursor-Based Pagination in PostgreSQL (Keyset vs OFFSET)

Runnable companion for the StackPractices recipe at <https://stackpractices.com/recipes/cursor-pagination-postgresql/>.

This repository is not just a pagination snippet. It includes the benchmark and correctness harness used to verify the recipe: duplicate sort keys, backward navigation, NULL sort keys, mixed-direction ordering, filter-bound cursors, deletes, and late inserts.

## Files

| File | Language | Description |
|------|----------|-------------|
| `schema.sql` | SQL | Table schema, composite indexes, partial index, generated column |
| `cursor_pagination.ts` | TypeScript | `pg` repository with signed, filter-bound cursors |
| `cursor_pagination.py` | Python | Async implementation with `asyncpg` |
| `CursorPagination.java` | Java | JDBC implementation with HMAC-signed cursors |
| `benchmark.py` | Python | OFFSET vs keyset benchmark over 1.2M rows |
| `correctness_test.py` | Python | Executable edge-case matrix |
| `demo_walk.py` | Python | Visual forward/backward pagination walk over the fixture |
| `docker-compose.yml` | Docker | PostgreSQL 17 test instance |
| `benchmark_results.json` | JSON | Last measured benchmark output |
| `benchmark_plan_100k.txt` | Text | Raw `EXPLAIN (ANALYZE,BUFFERS)` plans at depth 100k |
| `correctness_results.json` | JSON | Last correctness-matrix output |

## Run the evidence

```bash
# 1. Start PostgreSQL 17 on localhost:55432
docker compose up -d

# 2. Install the small Python test dependency
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Measure OFFSET vs keyset; reseeds 1.2M rows
python benchmark.py

# 4. Run the edge-case matrix; reseeds a 42-row fixture
python correctness_test.py

# 5. Watch a forward/backward pagination walk
python demo_walk.py
```

The benchmark writes `benchmark_results.json` and `benchmark_plan_100k.txt`. The correctness harness writes `correctness_results.json` and exits non-zero if any case fails.

## Last measured result

Measured on 2026-12-05 with PostgreSQL 17.12 in Docker Desktop on Windows, 1,200,000 rows, page size 20, three runs per query, filtering `status = 'published' AND deleted_at IS NULL`:

| Depth | OFFSET median | Keyset median | Speedup |
|---:|---:|---:|---:|
| 0 | 0.032 ms | 0.032 ms | 1.0× |
| 10,000 | 1.168 ms | 0.023 ms | 50.8× |
| 100,000 | 12.472 ms | 0.067 ms | 186.1× |
| 1,000,000 | 139.894 ms | 0.046 ms | 3,041.2× |

The important part is not the exact millisecond value on another machine. It is the shape: OFFSET scans deeper and deeper into the index; keyset starts at the cursor and reads only the next page.

## Cursor contract

The cursor payload is versioned and contains the sort identifier, cursor values, a digest of the filters, and an expiration timestamp. The payload is base64url-encoded and signed with HMAC. Base64 is encoding, not protection; the signature and strict validation are what make it safe to expose as an opaque API token.
