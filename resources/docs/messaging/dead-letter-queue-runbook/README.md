# Dead Letter Queue Runbook — Multi-Broker Operations Drill

Companion to the StackPractices doc [Dead Letter Queue Runbook](https://stackpractices.com/docs/dead-letter-queue-runbook/).

This repository contains a reproducible DLQ operations drill, not a broker simulation. It seeds six representative failures into RabbitMQ 4.4.1, Kafka 4.4.0, and SQS on LocalStack 4.11.1, exports the backlog before destructive operations, classifies the messages, replays a canary and one controlled batch, documents three discards, holds one duplicate-risk message, and verifies the final broker state. RabbitMQ seeding publishes to the source queue and dead-letters each message with a real `basic.nack` requeue-false, so the `x-death`/`x-acquired-count` headers in the exports are broker-generated rather than written by the fixture.

The measured output is intentionally small: six messages per broker are enough to expose the operational difference between visible queue depth, export custody, Kafka replay lag, and Kafka topic retention.

## Quick start

Requires Docker with Compose v2.

```bash
# Start the isolated brokers.
docker compose up -d localstack rabbitmq kafka

# Run the complete drill and regenerate exports/results.
docker compose run --rm runner scripts/run_drill.py

# Run the policy tests for the classification rules.
docker compose run --rm runner -m pytest -q tests/test_classification.py

# Regenerate the four SVG evidence charts.
docker compose run --rm runner scripts/render_depth_timeline.py

# Remove the ephemeral containers and volumes.
docker compose down -v
```

The RabbitMQ management interface is published at <http://localhost:15672> (admin/admin) so the broker state can be inspected while the drill is running.

A passing drill prints `verification: pass`. The checked-in outputs were measured on 2026-12-26 in the same Compose environment. Run it from a clean Compose state; if you already ran it once, use `docker compose down -v` before starting the brokers again because Kafka topics and consumer-group offsets are stateful.

## Operational artifacts

| File | Purpose |
| --- | --- |
| `incident-card.md` / `incident-card.es.md` | Copyable incident card in English and Spanish |
| `decision-record.md` / `decision-record.es.md` | Replay/discard/hold approval record in English and Spanish |
| `examples/incident-card-filled.md` | Filled incident card produced from the drill |
| `examples/decision-record-filled.md` | Filled decision record produced from the drill |
| `monitoring/prometheus-rules.yaml` | Prometheus alert rules for actionable backlog, age, RabbitMQ growth, Kafka lag, and long-running replay |
| `fixtures/drill-messages.json` | Six-message failure fixture used for every broker |

## Evidence outputs

| File | What it records |
| --- | --- |
| `exports/rabbitmq-backlog.jsonl` | RabbitMQ backlog exported before selective replay |
| `exports/sqs-backlog.jsonl` | SQS backlog exported before selective replay |
| `exports/kafka-backlog.jsonl` | Kafka DLQ records exported for the same classification |
| `results/triage-inspection.json` | Bounded inspection sample per broker |
| `results/triage-summary.txt` | Human-readable classification and disposition summary |
| `results/run-events.jsonl` | Ordered operational events from seed through verification |
| `results/run-summary.json` | Final depths, Kafka replay lag, retained records, methodology, and caveats |
| `results/depth-samples.jsonl` | Phase-by-phase depth/lag series used by the SVGs |
| `results/promtool-check.txt` | `promtool` validation output for the alert rules |
| `results/captures/dlq-replay-terminal.mp4` | Terminal recording of the classify/dry-run/canary/batch/idempotent-rerun progression |
| `results/captures/dlq-replay-terminal-poster.webp` | Poster frame of the terminal recording |
| `results/captures/rabbitmq-queues-post-closeout.webp` | Management UI capture of the post-closeout queue depths |
| `results/captures/rabbitmq-dlq-message-xdeath.webp` | Management UI capture of the held message's broker-generated `x-death` headers |

The four `results/dlq-runbook-depth-timeline*.svg` files are generated artifacts in desktop/mobile and English/Spanish variants. They are committed so the website can reference stable evidence without running JavaScript.

## Evidence captures

The visual evidence is reproducible; none of it is a manual screenshot. The order matters because each step consumes broker state:

```bash
# 1. Run the canonical drill; RabbitMQ ends in the post-closeout state.
docker compose run --rm runner scripts/run_drill.py

# 2. Capture the management UI evidence (runs on the host, not in Compose).
#    Requires: pip install playwright pillow && playwright install chromium
python scripts/capture_management_ui.py

# 3. Re-seed only RabbitMQ so the replay progression is visible again.
docker compose run --rm runner scripts/seed_rabbitmq.py

# 4. Render the terminal recording from its versioned tape. Requires vhs 2.x.
vhs scripts/dlq-replay-terminal.tape
```

## Replay tooling

`scripts/dlq_replay_tool.py` is the small operational CLI described in the article. It can classify an export, dry-run a category selection, replay RabbitMQ/SQS exports with rate limits, process Kafka replay work by committed progress, and preserve resumable state. Example:

```bash
docker compose run --rm runner \
  scripts/dlq_replay_tool.py classify \
  --input exports/kafka-backlog.jsonl

docker compose run --rm runner \
  scripts/dlq_replay_tool.py rabbitmq-replay \
  --input exports/rabbitmq-backlog.jsonl \
  --categories transient_outage,schema_mismatch_fixed \
  --batch-size 1 \
  --rate-per-second 5 \
  --dry-run
```

The tool is a hardened reference implementation, not a hosted production service. Production credentials, network policy, schema validation, and downstream verification still belong to the operating team.

## Caveats

- SQS behavior is exercised against LocalStack. AWS-native redrive throughput and task semantics are documented in the article rather than claimed from this drill.
- Kafka DLQ topics retain replayed and discarded records. Replay progress is measured by replay-consumer lag, not topic size.
- RabbitMQ and SQS selective replay uses export files because neither broker offers selective destructive replay as a primitive.
- The Compose Kafka service is a single-node lab cluster. Do not copy its replication or controller settings into production.
