# SQL Injection Prevention — Companion Code

Runnable cross-stack harness for the recipe [SQL Injection Prevention: Verified Parameterized Queries](https://stackpractices.com/recipes/sql-injection-prevention/).

The lab starts PostgreSQL 16.11 in Docker, runs the same seven cases through Python (`psycopg` and SQLAlchemy), Node.js (`pg` and Sequelize), and Java (JDBC and jOOQ), and writes machine-readable evidence plus a readable transcript. Each runner uses its own schema and seeds the same rows, so the outputs are comparable.

## What it verifies

| Case | What the harness shows |
| --- | --- |
| `classic_injection` | A concatenated email query returns unrelated rows; the bound version returns none for the same payload. |
| `legitimate_apostrophe` | Concatenation breaks a valid email such as `o'connor@example.com`; binding returns the right row. |
| `order_by_allowlist` | A malicious sort key is rejected before SQL is built. |
| `sort_direction_allowlist` | A malicious sort direction is rejected before SQL is built. |
| `like_wildcards` | A bound but unescaped `LIKE` pattern overmatches; escaping `%` and `_` makes them literal. |
| `orm_raw_escape_hatch` | Interpolating into SQLAlchemy `text()`, a Sequelize raw query, or a jOOQ plain-SQL query reopens injection; ORM binding keeps the value as data. |
| `second_order_injection` | A value inserted safely can still inject later if a second query concatenates it. |

The `ORDER BY` cases verify rejection before execution. They do not run a destructive payload.

## Run the harness

Requirements: Docker with Compose v2 and Python 3.10+ on the host. Python only orchestrates the containers; the database and language runners all execute inside Docker.

```bash
python lab/run_harness.py
```

The script builds the runner images, starts a disposable PostgreSQL container, runs every stack, aggregates the results, and tears the lab down. A successful run ends with:

```text
PASS cross-stack harness: results/cross-stack-results.json and results/transcript.md
```

## Outputs

| File | Contents |
| --- | --- |
| `results/cross-stack-results.json` | Combined machine-readable matrix for Python, Node.js, and Java. |
| `results/transcript.md` | Readable transcript of the same run, including driver and database versions. |
| `results/python.json`, `results/node.json`, `results/java.json` | Raw per-stack outputs. |
| `results/python.txt`, `results/node.txt`, `results/java.txt` | Short per-stack console transcripts. |
| `results/postgres-protocol-log.txt` | Filtered PostgreSQL statement-log excerpt showing concatenated SQL next to extended-protocol execution with a `$1` parameter. |
| `results/captures/sql-injection-harness-terminal.mp4` | Terminal recording of the three runners and aggregator passing. |
| `results/captures/sql-injection-harness-terminal-poster.webp` | Poster frame extracted from the end of the recording. |

## Copy-paste source files

| File | What it contains |
| --- | --- |
| `python/parameterized_queries.py` | psycopg patterns for bound values, ORDER BY allowlists, and LIKE escaping. |
| `node/parameterized_queries.js` | The same patterns with the `pg` driver. |
| `java/src/main/java/UserRepository.java` | The same patterns with JDBC `PreparedStatement`. |
| `python/runner.py`, `node/runner.js`, `java/src/main/java/SqlInjectionHarness.java` | Case runners that seed data, execute the negative controls, and write evidence. |
| `docker-compose.yml` | PostgreSQL plus the three isolated runner services. |
| `review-patterns.txt` | Broad ripgrep patterns for finding SQL string construction before a merge. |
| `python/protocol_probe.py` | Small probe used to capture the PostgreSQL statement-log contrast. |
| `lab/capture_protocol_log.py` | Reproduces and extracts the protocol-log evidence. |
| `scripts/sql-injection-harness-terminal.tape` | VHS tape for the terminal recording. |
| `scripts/render_terminal_capture.py` | Builds the images, records the tape, optimizes the MP4, and extracts the poster. |

## Regenerate the evidence captures

The protocol excerpt and terminal video are reproducible artifacts, not one-off screenshots:

```bash
python lab/capture_protocol_log.py
python scripts/render_terminal_capture.py
```

`capture_protocol_log.py` builds the Python runner, executes the probe, filters the PostgreSQL log, and tears the lab down. `render_terminal_capture.py` builds all runner images, records the VHS tape, re-encodes the MP4 with faststart, and extracts the final poster frame. VHS and ffmpeg are only needed for the video regeneration step.

## Manual container run

```bash
docker compose build
docker compose up -d db
docker compose run --rm python-runner
docker compose run --rm node-runner
docker compose run --rm java-runner
docker compose run --rm aggregator
docker compose down --remove-orphans
```

Use `COMPOSE_PROJECT_NAME=sqlinjectionprevention` if you run the commands outside `lab/run_harness.py` and want the same isolated project name.

## Source

- https://stackpractices.com/recipes/sql-injection-prevention/
- https://stackpractices.com/es/recipes/sql-injection-prevention/
