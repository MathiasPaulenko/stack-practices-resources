# Dead Letter Queue Lab

Companion code for the StackPractices dead-letter queue recipe.

This is not a collection of disconnected snippets. `scripts/run-lab.sh` starts LocalStack, RabbitMQ 4, and Kafka 4.4.0, publishes the same schema-invalid order payload to each system, and records what actually reaches the DLQ.

## What the lab covers

- **Amazon SQS on LocalStack**: a standard queue with `maxReceiveCount=3`, `VisibilityTimeout=2`, and a redrive policy.
- **RabbitMQ 4**: a quorum queue with a policy-controlled dead-letter exchange and `delivery-limit=3`.
- **Kafka classic consumer group**: client-managed dead-letter topic with explicit error headers.
- **Kafka share group**: broker-side DLQ using Kafka 4.4, `share.version=2`, explicit `AcknowledgeType.REJECT`, and `errors.deadletterqueue.copy.record.enable=true`.

Kafka Connect is discussed in the recipe but is not part of the executable lab.

## Requirements

- Docker with Docker Compose
- Python 3.11+
- Python packages: `pika` and `boto3`

```bash
python -m pip install pika boto3
```

The Kafka clients are compiled and run inside the Maven Docker image; a local JDK is not required.

## Run the experiment

```bash
bash scripts/run-lab.sh
```

The script recreates the local containers, runs the four experiments, and leaves the measured artifacts in `results/`. It removes the Docker Compose project when it exits.

## Regenerate the management console captures

The RabbitMQ triage screenshots in `results/` are not manual artifacts. `scripts/capture-rabbitmq-triage.py` starts the `rabbitmq` service, dead-letters the poison message with scripted rejections, and crops two pieces of evidence from the management console at `http://localhost:15672` with headless Chromium:

```bash
python -m pip install pika playwright Pillow
python -m playwright install chromium
python scripts/capture-rabbitmq-triage.py
```

The script removes the Compose project when it finishes; pass `--keep-up` to leave RabbitMQ running for manual inspection (login `guest`/`guest`).

## Important output files

- `results/rabbitmq-result.json` — observed deliveries, `x-delivery-count`, and the real `x-death` headers.
- `results/sqs-result.json` — receive counts before redrive and the attributes preserved in the DLQ.
- `results/kafka-classic-dlq-output.txt` — the client-managed DLT record with custom error headers.
- `results/kafka-share-dlq-output.txt` — the broker-written share-group DLQ record with `__dlq.errors.*` headers.
- `results/evidence-matrix.json` — normalized dataset used by the article.
- `results/evidence-matrix.md` — the comparison table in Markdown.
- `results/dlq-capability-matrix.svg` and `results/dlq-capability-matrix-mobile.svg` — visualizations generated from the measured dataset. The `.es.svg` variants contain the same evidence with Spanish labels.
- `results/dlq-replay-flow.svg` and `results/dlq-replay-flow-mobile.svg` — the replay-loop diagram with its re-poisoning points, plus `.es.svg` variants. This one is an operational model, not measured output.
- `results/rabbitmq-triage-dlq-message.webp` — the dead-lettered message in the management console with the `x-death` array expanded.
- `results/rabbitmq-triage-queue-depth.webp` — the queues overview with the DLQ holding the poison message.

## Measured results worth reading twice

The RabbitMQ quorum queue delivered the poison message four times with `delivery-limit=3`: the fourth delivery carried `x-delivery-count=3`, and the next rejection dead-lettered it with `x-first-death-reason=delivery_limit`.

The share-group lab also exposes a single-broker Kafka trap: without `share.coordinator.state.topic.replication.factor=1` and `share.coordinator.state.topic.min.isr=1`, consumers join the share group but never receive records because the internal `__share_group_state` topic cannot be created. The Docker Compose file sets both values deliberately.

## File map

- `fixtures/poison-order.json` — the same invalid payload used across brokers.
- `experiments/rabbitmq_dlx_experiment.py` — RabbitMQ policy/quorum experiment.
- `experiments/sqs_redrive_experiment.py` — SQS redrive experiment against LocalStack.
- `experiments/kafka/src/main/java/com/stackpractices/dlq/ClassicDltExperiment.java` — classic consumer-group DLT implementation.
- `experiments/kafka/src/main/java/com/stackpractices/dlq/ShareGroupDlqExperiment.java` — share consumer that explicitly rejects the poison record.
- `scripts/run-lab.sh` — end-to-end runner.
- `scripts/build-evidence-matrix.py` — dataset and SVG generator.
- `scripts/build-replay-flow-diagram.py` — replay-loop diagram generator.
- `scripts/capture-rabbitmq-triage.py` — scripted management-console capture.

The root-level `sqs-dlq-setup.sh`, `rabbitmq_dlq_consumer.py`, and `kafka_dlq_consumer.js` files are smaller standalone examples kept for readers who only need one broker. The measured evidence comes from `experiments/` and `results/`.
