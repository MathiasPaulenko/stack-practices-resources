#!/usr/bin/env python3
"""Run the multi-broker semantics lab and write stable evidence artifacts."""
import csv
import json
import subprocess
import sys
import threading
import time
import warnings
from collections import defaultdict
from datetime import date
from pathlib import Path

import boto3
import pika
from kafka import KafkaAdminClient, KafkaConsumer, KafkaProducer

warnings.filterwarnings(
    "ignore",
    message="BlockingConnection is deprecated.*",
    category=DeprecationWarning,
)
from kafka.admin import NewTopic
from kafka.errors import TopicAlreadyExistsError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from order_events import (  # noqa: E402
    EVENT_TYPE,
    build_batch,
    dumps,
    poison_order_placed,
    validate_order_placed,
)

RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)

KAFKA_BOOTSTRAP = "127.0.0.1:9092"
KAFKA_TOPIC = "orders.placed"
KAFKA_VALIDATION_TOPIC = "orders.validation"
KAFKA_DLQ_TOPIC = "orders.dlq"
RABBIT_URL = "amqp://localhost"
LOCALSTACK_ENDPOINT = "http://localhost:4566"
RUN_DATE = date.today().isoformat()


def write_lines(path, lines):
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def wait_for_kafka():
    deadline = time.time() + 45
    while time.time() < deadline:
        try:
            admin = KafkaAdminClient(
                bootstrap_servers=KAFKA_BOOTSTRAP,
                client_id="semantics-matrix-admin",
                request_timeout_ms=5000,
            )
            admin.list_topics()
            return admin
        except Exception:
            time.sleep(1)
    raise RuntimeError("Kafka did not become ready on 127.0.0.1:9092")


def recreate_kafka_topics(admin):
    wanted = {
        KAFKA_TOPIC: 3,
        KAFKA_VALIDATION_TOPIC: 1,
        KAFKA_DLQ_TOPIC: 1,
    }
    existing = set(admin.list_topics())
    present = [topic for topic in wanted if topic in existing]
    if present:
        admin.delete_topics(present)
        deadline = time.time() + 20
        while time.time() < deadline:
            existing = set(admin.list_topics())
            if not any(topic in existing for topic in present):
                break
            time.sleep(0.5)

    topics = [
        NewTopic(name=name, num_partitions=partitions, replication_factor=1)
        for name, partitions in wanted.items()
    ]
    try:
        admin.create_topics(topics)
    except TopicAlreadyExistsError:
        pass

    deadline = time.time() + 20
    while time.time() < deadline:
        existing = set(admin.list_topics())
        if all(topic in existing for topic in wanted):
            return
        time.sleep(0.5)
    raise RuntimeError("Kafka topics were not created")


def kafka_producer():
    return KafkaProducer(
        bootstrap_servers=KAFKA_BOOTSTRAP,
        key_serializer=lambda key: key.encode("utf-8"),
        value_serializer=lambda value: value.encode("utf-8"),
        acks="all",
        retries=5,
        max_in_flight_requests_per_connection=1,
    )


def consume_kafka_group(topic, group_id, count, timeout_ms=5000, commit=False):
    consumer = KafkaConsumer(
        topic,
        bootstrap_servers=KAFKA_BOOTSTRAP,
        group_id=group_id,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        consumer_timeout_ms=timeout_ms,
        key_deserializer=lambda raw: raw.decode("utf-8"),
        value_deserializer=lambda raw: json.loads(raw.decode("utf-8")),
    )
    rows = []
    for message in consumer:
        rows.append(message)
        if len(rows) >= count:
            break
    if commit:
        consumer.commit()
    consumer.close()
    return rows


def run_kafka_drill(events):
    lines = ["KAFKA DRILL"]
    evidence = {}
    admin = wait_for_kafka()
    recreate_kafka_topics(admin)
    admin.close()

    publisher_run = subprocess.run(
        [sys.executable, str(ROOT / "kafka_publisher.py")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if publisher_run.returncode != 0:
        raise RuntimeError(f"kafka_publisher.py failed: {publisher_run.stderr.strip()}")
    published = [
        json.loads(line)
        for line in publisher_run.stdout.splitlines()
        if line.strip().startswith("{")
    ]
    if len(published) != 6:
        raise AssertionError(f"kafka_publisher.py published {len(published)} events, expected 6")

    lines.append("published")
    for row in published:
        lines.append(
            "  {id} key={key} partition={partition} offset={offset}".format(**row)
        )

    inventory = consume_kafka_group(KAFKA_TOPIC, "inventory-service", 6)
    billing = consume_kafka_group(KAFKA_TOPIC, "billing-service", 6)
    lines.append(
        f"fanout inventory={len(inventory)} billing={len(billing)} expected=6+6"
    )

    by_key = defaultdict(list)
    for message in inventory:
        by_key[message.key].append(message)
    for key in sorted(by_key):
        sequences = [row.value["data"]["sequence"] for row in by_key[key]]
        partitions = sorted({row.partition for row in by_key[key]})
        offsets = [row.offset for row in by_key[key]]
        lines.append(
            f"ordering {key} partitions={partitions} offsets={offsets} sequences={sequences}"
        )
        if sequences != [1, 2, 3] or len(partitions) != 1:
            raise AssertionError(f"Kafka per-key ordering failed for {key}")

    group = "duplicate-drill"
    first_consumer = KafkaConsumer(
        KAFKA_TOPIC,
        bootstrap_servers=KAFKA_BOOTSTRAP,
        group_id=group,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        key_deserializer=lambda raw: raw.decode("utf-8"),
        value_deserializer=lambda raw: json.loads(raw.decode("utf-8")),
    )
    first = next(first_consumer)
    first_consumer.close()

    second_consumer = KafkaConsumer(
        KAFKA_TOPIC,
        bootstrap_servers=KAFKA_BOOTSTRAP,
        group_id=group,
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        key_deserializer=lambda raw: raw.decode("utf-8"),
        value_deserializer=lambda raw: json.loads(raw.decode("utf-8")),
    )
    second = next(second_consumer)
    duplicate = first.value["id"] == second.value["id"]
    second_consumer.commit()
    second_consumer.close()
    lines.append(
        f"duplicate-after-crash id={second.value['id']} duplicate={str(duplicate).lower()} reason=processed-before-offset-commit"
    )
    if not duplicate:
        raise AssertionError("Kafka duplicate drill did not redeliver the uncommitted event")

    committed = consume_kafka_group(KAFKA_TOPIC, "replay-drill", 6, commit=True)
    replay_consumer = KafkaConsumer(
        bootstrap_servers=KAFKA_BOOTSTRAP,
        group_id="replay-drill",
        enable_auto_commit=False,
        key_deserializer=lambda raw: raw.decode("utf-8"),
        value_deserializer=lambda raw: json.loads(raw.decode("utf-8")),
    )
    replay_consumer.subscribe([KAFKA_TOPIC])
    assignment_deadline = time.time() + 8
    while not replay_consumer.assignment() and time.time() < assignment_deadline:
        replay_consumer.poll(timeout_ms=500)
    if not replay_consumer.assignment():
        raise AssertionError("Kafka replay consumer never received a partition assignment")
    replay_consumer.seek_to_beginning()
    replayed = []
    deadline = time.time() + 8
    while len(replayed) < 6 and time.time() < deadline:
        batch = replay_consumer.poll(timeout_ms=1000)
        for records in batch.values():
            replayed.extend(records)
    replay_consumer.close()
    lines.append(
        f"replay committed={len(committed)} replayed-after-seek={len(replayed)}"
    )
    if len(replayed) < 6:
        raise AssertionError("Kafka replay drill did not reread the retained events")

    poison = poison_order_placed()
    producer = kafka_producer()
    producer.send(
        KAFKA_VALIDATION_TOPIC,
        key=poison["subject"],
        value=dumps(poison),
    ).get(timeout=10)

    validation_consumer = KafkaConsumer(
        KAFKA_VALIDATION_TOPIC,
        bootstrap_servers=KAFKA_BOOTSTRAP,
        group_id="validation-drill",
        auto_offset_reset="earliest",
        enable_auto_commit=False,
        consumer_timeout_ms=10000,
        key_deserializer=lambda raw: raw.decode("utf-8"),
        value_deserializer=lambda raw: json.loads(raw.decode("utf-8")),
    )
    poison_message = next(iter(validation_consumer))
    try:
        validate_order_placed(poison_message.value)
        raise AssertionError("poison event unexpectedly validated")
    except ValueError as error:
        producer.send(
            KAFKA_DLQ_TOPIC,
            key=poison_message.key,
            value=dumps(poison_message.value),
        ).get(timeout=10)
        reason = str(error)
    validation_consumer.commit()
    validation_consumer.close()

    dlq_rows = consume_kafka_group(KAFKA_DLQ_TOPIC, "dlq-reader", 1)
    lines.append(
        f"poison id={dlq_rows[0].value['id']} kafka-dlq=1 reason=\"{reason}\" mechanism=consumer-copy"
    )
    producer.close()

    evidence.update({
        "published": published,
        "fanout": {"inventory": len(inventory), "billing": len(billing)},
        "duplicate": duplicate,
        "replayed": len(replayed),
        "dlq": len(dlq_rows),
    })
    return lines, evidence


def rabbit_connection():
    return pika.BlockingConnection(pika.URLParameters(RABBIT_URL))


def rabbit_drain(channel, queue, count, timeout=5):
    rows = []
    deadline = time.time() + timeout
    while len(rows) < count and time.time() < deadline:
        method, properties, body = channel.basic_get(queue=queue, auto_ack=False)
        if method is None:
            time.sleep(0.05)
            continue
        rows.append((method, properties, json.loads(body.decode("utf-8"))))
        channel.basic_ack(method.delivery_tag)
    return rows


def rabbit_publish(channel, routing_key, event, exchange="orders.events"):
    channel.basic_publish(
        exchange=exchange,
        routing_key=routing_key,
        body=dumps(event).encode("utf-8"),
        properties=pika.BasicProperties(
            content_type="application/json",
            delivery_mode=2,
            message_id=event["id"],
        ),
    )


def run_rabbit_competition(events):
    results = []
    lock = threading.Lock()
    barrier = threading.Barrier(3)
    errors = []

    def worker(name):
        connection = None
        try:
            connection = rabbit_connection()
            channel = connection.channel()
            barrier.wait(timeout=5)
            deadline = time.time() + 8
            while time.time() < deadline:
                with lock:
                    finished = len(results) >= 6
                if finished:
                    break
                method, _properties, body = channel.basic_get(queue="compete.q", auto_ack=False)
                if method is None:
                    time.sleep(0.02)
                    continue
                event = json.loads(body.decode("utf-8"))
                sequence = event["data"]["sequence"]
                started_at = time.perf_counter()
                time.sleep(0.35 if sequence == 1 else 0.02)
                finished_at = time.perf_counter()
                channel.basic_ack(method.delivery_tag)
                with lock:
                    results.append({
                        "worker": name,
                        "id": event["id"],
                        "sequence": sequence,
                        "startedAt": started_at,
                        "finishedAt": finished_at,
                    })
            connection.close()
        except Exception as error:
            errors.append(error)
            if connection and connection.is_open:
                connection.close()

    threads = [threading.Thread(target=worker, args=(f"worker-{index}",)) for index in (1, 2)]
    for thread in threads:
        thread.start()
    barrier.wait(timeout=5)
    for thread in threads:
        thread.join(timeout=10)
    if errors:
        raise RuntimeError(f"RabbitMQ competing-consumer drill failed: {errors[0]}")
    if len(results) != 6:
        raise AssertionError(f"RabbitMQ competition consumed {len(results)} events, expected 6")
    return results


def run_rabbit_drill(events):
    lines = ["RABBITMQ DRILL"]
    connection = rabbit_connection()
    channel = connection.channel()

    channel.exchange_declare(exchange="orders.events", exchange_type="topic", durable=True)
    channel.exchange_declare(exchange="orders.dlx", exchange_type="fanout", durable=True)
    channel.queue_declare(queue="inventory.dlq", durable=True)
    channel.queue_bind(queue="inventory.dlq", exchange="orders.dlx", routing_key="")
    queue_args = {
        "x-dead-letter-exchange": "orders.dlx",
        "x-dead-letter-routing-key": "inventory.poison",
    }
    channel.queue_declare(queue="inventory.q", durable=True, arguments=queue_args)
    channel.queue_declare(queue="billing.q", durable=True)
    channel.queue_declare(queue="compete.q", durable=True)
    channel.queue_bind(queue="inventory.q", exchange="orders.events", routing_key="order.placed")
    channel.queue_bind(queue="billing.q", exchange="orders.events", routing_key="order.placed")
    for queue in ["inventory.q", "billing.q", "inventory.dlq", "compete.q"]:
        channel.queue_purge(queue)

    for event in events:
        rabbit_publish(channel, "order.placed", event)

    inventory = rabbit_drain(channel, "inventory.q", 6)
    billing = rabbit_drain(channel, "billing.q", 6)
    lines.append(f"fanout inventory={len(inventory)} billing={len(billing)} expected=6+6")
    if len(inventory) != 6 or len(billing) != 6:
        raise AssertionError("RabbitMQ fan-out drill failed")

    sequences_by_order = defaultdict(list)
    for _method, _properties, event in inventory:
        sequences_by_order[event["subject"]].append(event["data"]["sequence"])
    for order_id in sorted(sequences_by_order):
        sequences = sequences_by_order[order_id]
        lines.append(f"queue-order {order_id} sequences={sequences}")
        if sequences != [1, 2, 3]:
            raise AssertionError(f"RabbitMQ queue ordering failed for {order_id}")

    competition_events = [
        {
            **event,
            "id": f"compete-{index}",
            "subject": "compete-order",
            "data": {**event["data"], "orderId": "compete-order", "sequence": index},
        }
        for index, event in enumerate(events, start=1)
    ]
    for event in competition_events:
        rabbit_publish(channel, "compete.q", event, exchange="")
    competition = run_rabbit_competition(competition_events)
    completion_sequences = [row["sequence"] for row in competition]
    competition_zero = min(row["startedAt"] for row in competition)
    competition_trace = [
        {
            "worker": row["worker"],
            "id": row["id"],
            "sequence": row["sequence"],
            "startedAtMs": round((row["startedAt"] - competition_zero) * 1000, 1),
            "finishedAtMs": round((row["finishedAt"] - competition_zero) * 1000, 1),
            "durationMs": round((row["finishedAt"] - row["startedAt"]) * 1000, 1),
        }
        for row in sorted(competition, key=lambda item: item["startedAt"])
    ]
    lines.append(
        "competing-consumers publish=[1,2,3,4,5,6] "
        f"completion={completion_sequences}"
    )
    if completion_sequences[0] == 1:
        raise AssertionError("RabbitMQ competition did not expose completion reordering")

    redelivery_event = {
        **events[0],
        "id": "redelivery-order-1",
        "subject": "redelivery-order",
    }
    rabbit_publish(channel, "inventory.q", redelivery_event, exchange="")
    method, _properties, body = channel.basic_get(queue="inventory.q", auto_ack=False)
    while method is None:
        time.sleep(0.05)
        method, _properties, body = channel.basic_get(queue="inventory.q", auto_ack=False)
    first_redelivered = method.redelivered
    channel.basic_nack(method.delivery_tag, requeue=True)
    method, _properties, body = channel.basic_get(queue="inventory.q", auto_ack=False)
    while method is None:
        time.sleep(0.05)
        method, _properties, body = channel.basic_get(queue="inventory.q", auto_ack=False)
    lines.append(
        f"redelivery id={json.loads(body.decode('utf-8'))['id']} first={str(first_redelivered).lower()} second={str(method.redelivered).lower()}"
    )
    channel.basic_ack(method.delivery_tag)
    if first_redelivered or not method.redelivered:
        raise AssertionError("RabbitMQ redelivery flag drill failed")

    poison = poison_order_placed()
    rabbit_publish(channel, "inventory.q", poison, exchange="")
    method, _properties, body = channel.basic_get(queue="inventory.q", auto_ack=False)
    while method is None:
        time.sleep(0.05)
        method, _properties, body = channel.basic_get(queue="inventory.q", auto_ack=False)
    poison_event = json.loads(body.decode("utf-8"))
    try:
        validate_order_placed(poison_event)
        raise AssertionError("RabbitMQ poison event unexpectedly validated")
    except ValueError as error:
        reason = str(error)
        channel.basic_nack(method.delivery_tag, requeue=False)

    dlq_method, _dlq_properties, dlq_body = channel.basic_get(queue="inventory.dlq", auto_ack=False)
    while dlq_method is None:
        time.sleep(0.05)
        dlq_method, _dlq_properties, dlq_body = channel.basic_get(queue="inventory.dlq", auto_ack=False)
    dlq_event = json.loads(dlq_body.decode("utf-8"))
    lines.append(
        f"poison id={dlq_event['id']} rabbitmq-dlq=1 redelivered={str(dlq_method.redelivered).lower()} reason=\"{reason}\""
    )
    channel.basic_ack(dlq_method.delivery_tag)
    connection.close()

    evidence = {
        "fanout": {"inventory": len(inventory), "billing": len(billing)},
        "completionSequences": completion_sequences,
        "competitionTrace": competition_trace,
        "redelivered": True,
        "dlq": 1,
    }
    return lines, evidence


def aws_client(service):
    return boto3.client(
        service,
        endpoint_url=LOCALSTACK_ENDPOINT,
        region_name="us-east-1",
        aws_access_key_id="test",
        aws_secret_access_key="test",
    )


def receive_sqs_message(sqs, queue_url, delete=True, timeout=8):
    deadline = time.time() + timeout
    while time.time() < deadline:
        response = sqs.receive_message(
            QueueUrl=queue_url,
            MaxNumberOfMessages=1,
            WaitTimeSeconds=1,
            AttributeNames=["ApproximateReceiveCount"],
        )
        messages = response.get("Messages", [])
        if messages:
            if delete:
                sqs.delete_message(
                    QueueUrl=queue_url,
                    ReceiptHandle=messages[0]["ReceiptHandle"],
                )
            return messages[0]
    raise AssertionError(f"no SQS message arrived at {queue_url}")


def drain_sqs(sqs, queue_url):
    while True:
        response = sqs.receive_message(
            QueueUrl=queue_url,
            MaxNumberOfMessages=10,
            WaitTimeSeconds=0,
        )
        messages = response.get("Messages", [])
        if not messages:
            return
        for message in messages:
            sqs.delete_message(
                QueueUrl=queue_url,
                ReceiptHandle=message["ReceiptHandle"],
            )


def run_eventbridge_drill(events):
    lines = ["EVENTBRIDGE DRILL"]
    events_client = aws_client("events")
    sqs = aws_client("sqs")

    try:
        events_client.create_event_bus(Name="orders-bus")
    except events_client.exceptions.ResourceAlreadyExistsException:
        pass

    queues = {}
    arns = {}
    for name in ["eda-inventory", "eda-billing"]:
        queue = sqs.create_queue(
            QueueName=name,
            Attributes={"VisibilityTimeout": "1"},
        )
        queues[name] = queue["QueueUrl"]
        attrs = sqs.get_queue_attributes(
            QueueUrl=queue["QueueUrl"],
            AttributeNames=["QueueArn"],
        )["Attributes"]
        arns[name] = attrs["QueueArn"]
        drain_sqs(sqs, queue["QueueUrl"])

    pattern = json.dumps({
        "source": ["lab.order-service"],
        "detail-type": [EVENT_TYPE],
    })
    events_client.put_rule(
        Name="order-placed-fanout",
        EventBusName="orders-bus",
        EventPattern=pattern,
        State="ENABLED",
    )
    target_response = events_client.put_targets(
        Rule="order-placed-fanout",
        EventBusName="orders-bus",
        Targets=[
            {"Id": "inventory", "Arn": arns["eda-inventory"]},
            {"Id": "billing", "Arn": arns["eda-billing"]},
        ],
    )
    if target_response["FailedEntryCount"] != 0:
        raise AssertionError(f"EventBridge target setup failed: {target_response}")

    def put_order_events(batch):
        response = events_client.put_events(Entries=[{
            "EventBusName": "orders-bus",
            "Source": "lab.order-service",
            "DetailType": EVENT_TYPE,
            "Detail": json.dumps(event, separators=(",", ":"), sort_keys=True),
        } for event in batch])
        if response["FailedEntryCount"] != 0:
            raise AssertionError(f"EventBridge put_events failed: {response}")
        return response

    put_response = put_order_events(events)
    inventory_messages = [
        receive_sqs_message(sqs, queues["eda-inventory"], delete=True)
        for _ in events
    ]
    billing_messages = [
        receive_sqs_message(sqs, queues["eda-billing"], delete=True)
        for _ in events
    ]
    expected_ids = sorted(event["id"] for event in events)
    inventory_ids = sorted(json.loads(message["Body"])["detail"]["id"] for message in inventory_messages)
    billing_ids = sorted(json.loads(message["Body"])["detail"]["id"] for message in billing_messages)
    matched = inventory_ids == expected_ids and billing_ids == expected_ids
    lines.append(
        f"fanout inventory={len(inventory_messages)} billing={len(billing_messages)} "
        f"failedTargetCount={put_response['FailedEntryCount']} "
        f"matchedDetailIds={str(matched).lower()}"
    )
    if not matched:
        raise AssertionError(
            f"EventBridge fan-out ids diverged: inventory={inventory_ids} billing={billing_ids}"
        )

    # Redelivery is easier to read with one message in the queue: the second
    # receive must be the same message, not another member of the batch.
    redelivery_zero = time.perf_counter()
    put_order_events([events[0]])
    inventory_message = receive_sqs_message(sqs, queues["eda-inventory"], delete=False)
    first_received_at = time.perf_counter()
    first_receive_count = int(inventory_message["Attributes"]["ApproximateReceiveCount"])
    first_message_id = inventory_message["MessageId"]
    time.sleep(2)
    redelivered_message = receive_sqs_message(sqs, queues["eda-inventory"], delete=True)
    second_received_at = time.perf_counter()
    second_receive_count = int(redelivered_message["Attributes"]["ApproximateReceiveCount"])
    same_message = redelivered_message["MessageId"] == first_message_id
    lines.append(
        f"sqs-redelivery sameMessage={str(same_message).lower()} receiveCounts={first_receive_count}->{second_receive_count}"
    )
    if not same_message or second_receive_count <= first_receive_count:
        raise AssertionError("SQS redelivery drill failed")

    evidence = {
        "fanout": {
            "inventory": len(inventory_messages),
            "billing": len(billing_messages),
        },
        "matchedDetailIds": matched,
        "sqsRedelivered": same_message,
        "receiveCounts": [first_receive_count, second_receive_count],
        "redeliveryTimeline": {
            "publishedAtMs": 0.0,
            "firstReceiveAtMs": round((first_received_at - redelivery_zero) * 1000, 1),
            "visibilityTimeoutMs": 1000,
            "secondReceiveAtMs": round((second_received_at - redelivery_zero) * 1000, 1),
            "sameMessage": same_message,
        },
    }
    return lines, evidence


def matrix_rows():
    return [
        {
            "capability": "fan-out to independent consumers",
            "Kafka": "yes — consumer groups",
            "RabbitMQ": "yes — exchange bindings",
            "EventBridge": "yes — rule targets",
        },
        {
            "capability": "ordering under parallel consumption",
            "Kafka": "per key/partition only",
            "RabbitMQ": "receipt order only; completion reorders",
            "EventBridge": "no ordering promise measured",
        },
        {
            "capability": "replay after committed processing",
            "Kafka": "yes — retained log",
            "RabbitMQ": "no after ack",
            "EventBridge": "separate archive feature, not run",
        },
        {
            "capability": "duplicate or redelivery exposure",
            "Kafka": "yes before offset commit",
            "RabbitMQ": "yes redelivered=true",
            "EventBridge": "yes through SQS visibility timeout",
        },
        {
            "capability": "dead-lettering a poison event",
            "Kafka": "consumer-implemented copy",
            "RabbitMQ": "yes — DLX observed",
            "EventBridge": "target-specific; not exercised",
        },
        {
            "capability": "broker validates the event schema",
            "Kafka": "no",
            "RabbitMQ": "no",
            "EventBridge": "no",
        },
    ]


def main():
    events = build_batch()
    kafka_lines, kafka_evidence = run_kafka_drill(events)
    rabbit_lines, rabbit_evidence = run_rabbit_drill(events)
    eventbridge_lines, eventbridge_evidence = run_eventbridge_drill(events)

    transcript = [
        "event-driven-architecture semantics matrix run",
        "input: 6 fixed OrderPlaced CloudEvents; order-1001/order-1003 sequences 1-3 interleaved",
        "",
        *kafka_lines,
        "",
        *rabbit_lines,
        "",
        *eventbridge_lines,
    ]
    write_lines(RESULTS / "run-transcript.txt", transcript)
    write_lines(RESULTS / "kafka-drill.txt", kafka_lines)
    write_lines(RESULTS / "rabbitmq-drill.txt", rabbit_lines)
    write_lines(RESULTS / "eventbridge-drill.txt", eventbridge_lines)

    dataset = {
        "methodology": {
            "runDate": RUN_DATE,
            "command": "python scripts/run_semantics_matrix.py",
            "input": "6 fixed OrderPlaced CloudEvents; order-1001/order-1003 sequences 1-3 interleaved",
            "images": {
                "kafka": "confluentinc/cp-kafka:7.5.0",
                "rabbitmq": "rabbitmq:4.4.1-management-alpine",
                "localstack": "localstack/localstack:4.11.1",
            },
            "clients": {
                "kafka-python": "2.2.15",
                "pika": "1.5.1",
                "boto3": "1.44.19",
            },
            "note": "EventBridge evidence is LocalStack-managed fan-out into SQS, not an AWS account run.",
        },
        "matrix": matrix_rows(),
        "scenarios": {
            "kafka": kafka_evidence,
            "rabbitmq": rabbit_evidence,
            "eventbridge": eventbridge_evidence,
        },
    }
    (RESULTS / "semantics-matrix.json").write_text(
        json.dumps(dataset, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    timing_dataset = {
        "methodology": {
            "runDate": RUN_DATE,
            "command": "python scripts/run_semantics_matrix.py",
            "units": "milliseconds since the first measured event in each drill",
            "note": "Timing traces explain ordering behavior; they are not throughput or latency benchmarks.",
        },
        "rabbitmqCompetition": {
            "description": "Two workers drain one RabbitMQ queue; sequence 1 is deliberately slow.",
            "completionSequences": rabbit_evidence["completionSequences"],
            "trace": rabbit_evidence["competitionTrace"],
        },
        "sqsRedelivery": {
            "description": "One SQS message is received, left undeleted past the visibility timeout, and received again.",
            "receiveCounts": eventbridge_evidence["receiveCounts"],
            "timeline": eventbridge_evidence["redeliveryTimeline"],
        },
    }
    (RESULTS / "failure-timeline.json").write_text(
        json.dumps(timing_dataset, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    with (RESULTS / "rabbitmq-competition-trace.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=["worker", "id", "sequence", "startedAtMs", "finishedAtMs", "durationMs"],
        )
        writer.writeheader()
        writer.writerows(rabbit_evidence["competitionTrace"])
    with (RESULTS / "sqs-redelivery-trace.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "publishedAtMs",
                "firstReceiveAtMs",
                "visibilityTimeoutMs",
                "secondReceiveAtMs",
                "sameMessage",
            ],
        )
        writer.writeheader()
        writer.writerow(eventbridge_evidence["redeliveryTimeline"])
    print("\n".join(transcript))
    print(f"\nWrote {RESULTS / 'semantics-matrix.json'}")


if __name__ == "__main__":
    main()
