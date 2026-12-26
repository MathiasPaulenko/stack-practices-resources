"""Broker operations for the DLQ runbook drill."""
from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable

import boto3
import pika
from botocore.exceptions import ClientError
from confluent_kafka import Consumer, KafkaError, KafkaException, Producer, TopicPartition
from confluent_kafka.admin import AdminClient, NewTopic


def json_safe(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if hasattr(value, "isoformat") and callable(value.isoformat):
        return value.isoformat()
    return value

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures" / "drill-messages.json"

CATEGORY_DISPOSITIONS = {
    "transient_outage": "replay",
    "schema_mismatch_fixed": "replay",
    "poison_payload": "discard",
    "superseded_event": "discard",
    "business_rejection": "discard",
    "duplicate_risk": "hold",
    "unknown": "hold",
}

REQUIRED_EVIDENCE = {
    "transient_outage": "dependency health check passed after the fix window",
    "schema_mismatch_fixed": "consumer version containing the schema fix is deployed",
    "poison_payload": "producer contract violation linked to the owning team",
    "superseded_event": "newer event id or source-of-truth state recorded",
    "business_rejection": "business owner approval for permanent discard",
    "duplicate_risk": "provider or ledger state checked before any replay",
    "unknown": "manual owner review",
}


@dataclass(frozen=True)
class DrillMessage:
    id: str
    key: str
    schema_version: int
    payload: dict[str, Any]

    @property
    def category(self) -> str:
        return classify_payload(self.payload)

    @property
    def body(self) -> bytes:
        return json.dumps(self.payload, separators=(",", ":"), sort_keys=True).encode("utf-8")

    @property
    def headers(self) -> dict[str, str]:
        return {
            "message_id": self.id,
            "failure_category": self.category,
            "schema_version": str(self.schema_version),
        }


def load_fixtures(path: Path = FIXTURES) -> list[DrillMessage]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    return [DrillMessage(**item) for item in raw]


def classify_payload(payload: dict[str, Any]) -> str:
    failure = payload.get("failure") or {}
    explicit = failure.get("category")
    if explicit in CATEGORY_DISPOSITIONS:
        return explicit

    error = str(failure.get("error", "")).lower()
    if "timeout" in error or "unavailable" in error or "connection" in error:
        return "transient_outage"
    if "schema" in error or "missing required field" in error:
        return "schema_mismatch_fixed"
    if "not numeric" in error or "contract violation" in error or "malformed" in error:
        return "poison_payload"
    if "superseded" in error or payload.get("superseded_by"):
        return "superseded_event"
    if "rejected" in error or "fraud" in error:
        return "business_rejection"
    if "unknown" in error or "duplicate" in error or "before committing" in error:
        return "duplicate_risk"
    return "unknown"


def disposition_for(category: str) -> str:
    return CATEGORY_DISPOSITIONS.get(category, "hold")


def evidence_required_for(category: str) -> str:
    return REQUIRED_EVIDENCE.get(category, REQUIRED_EVIDENCE["unknown"])


def write_jsonl(path: Path, records: Iterable[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")


def append_jsonl_sync(handle, record: dict[str, Any]) -> None:
    handle.write(json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n")
    handle.flush()
    os.fsync(handle.fileno())


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summarize_categories(messages: Iterable[DrillMessage]) -> dict[str, dict[str, int]]:
    summary: dict[str, dict[str, int]] = {}
    for message in messages:
        category = message.category
        disposition = disposition_for(category)
        bucket = summary.setdefault(category, {"messages": 0, "replay": 0, "discard": 0, "hold": 0})
        bucket["messages"] += 1
        bucket[disposition] += 1
    return summary


def count_dispositions(messages: Iterable[DrillMessage]) -> dict[str, int]:
    counts = {"replay": 0, "discard": 0, "hold": 0}
    for message in messages:
        counts[disposition_for(message.category)] += 1
    return counts


class RabbitMqLab:
    def __init__(
        self,
        host: str = "rabbitmq",
        user: str = "admin",
        password: str = "admin",
        main_queue: str = "runbook.orders",
        dlq: str = "runbook.orders.dlq",
    ) -> None:
        self.host = host
        self.user = user
        self.password = password
        self.main_queue = main_queue
        self.dlq = dlq
        credentials = pika.PlainCredentials(user, password)
        self.connection = pika.BlockingConnection(
            pika.ConnectionParameters(host=host, credentials=credentials, heartbeat=30)
        )
        self.channel = self.connection.channel()

    def declare(self) -> None:
        dlx = f"{self.main_queue}.dlx"
        self.channel.exchange_declare(exchange=dlx, exchange_type="direct", durable=True)
        self.channel.queue_declare(queue=self.dlq, durable=True, arguments={"x-queue-type": "quorum"})
        self.channel.queue_bind(queue=self.dlq, exchange=dlx, routing_key=self.dlq)
        self.channel.queue_declare(
            queue=self.main_queue,
            durable=True,
            arguments={
                "x-queue-type": "quorum",
                "x-dead-letter-exchange": dlx,
                "x-dead-letter-routing-key": self.dlq,
            },
        )

    def reset(self) -> None:
        token = base64.b64encode(f"{self.user}:{self.password}".encode()).decode()
        for name in (self.main_queue, self.dlq):
            queue = urllib.parse.quote(name, safe="")
            request = urllib.request.Request(f"http://{self.host}:15672/api/queues/%2F/{queue}", method="DELETE")
            request.add_header("Authorization", f"Basic {token}")
            try:
                urllib.request.urlopen(request, timeout=10)
            except urllib.error.HTTPError as exc:
                if exc.code != 404:
                    raise
        self.declare()

    def purge(self) -> None:
        self.channel.queue_purge(self.main_queue)
        self.channel.queue_purge(self.dlq)

    def depth(self, queue: str | None = None) -> int:
        target = queue or self.dlq
        declared = self.channel.queue_declare(queue=target, durable=True, passive=True)
        return int(declared.method.message_count)

    def seed(self, messages: list[DrillMessage]) -> None:
        self.reset()
        self.channel.confirm_delivery()
        for message in messages:
            self._publish(self.main_queue, message.body, message.headers, message.id)
        rejected = 0
        deadline = time.monotonic() + 15
        while rejected < len(messages) and time.monotonic() < deadline:
            method, _props, _body = self.channel.basic_get(queue=self.main_queue, auto_ack=False)
            if method is None:
                time.sleep(0.1)
                continue
            self.channel.basic_nack(method.delivery_tag, requeue=False)
            rejected += 1
        if rejected != len(messages):
            raise RuntimeError(f"RabbitMQ seed dead-lettered {rejected} of {len(messages)} messages")
        deadline = time.monotonic() + 10
        while self.depth() != len(messages) and time.monotonic() < deadline:
            time.sleep(0.1)
        if self.depth() != len(messages):
            raise RuntimeError(f"RabbitMQ DLQ depth is {self.depth()} after dead-letter seeding, expected {len(messages)}")

    def _publish(self, queue: str, body: bytes, headers: dict[str, str], message_id: str) -> None:
        published = self.channel.basic_publish(
            exchange="",
            routing_key=queue,
            body=body,
            properties=pika.BasicProperties(
                delivery_mode=2,
                content_type="application/json",
                message_id=message_id,
                headers=headers,
            ),
            mandatory=True,
        )
        if published is False:
            raise RuntimeError(f"RabbitMQ did not confirm publish to {queue}")

    def inspect(self, limit: int = 20) -> list[dict[str, Any]]:
        queue = urllib.parse.quote(self.dlq, safe="")
        url = f"http://{self.host}:15672/api/queues/%2F/{queue}/get"
        payload = json.dumps({
            "count": limit,
            "ackmode": "ack_requeue_true",
            "encoding": "auto",
            "truncate": 50000,
        }).encode("utf-8")
        request = urllib.request.Request(url, data=payload, method="POST")
        request.add_header("Content-Type", "application/json")
        token = base64.b64encode(f"{self.user}:{self.password}".encode()).decode()
        request.add_header("Authorization", f"Basic {token}")
        try:
            with urllib.request.urlopen(request, timeout=10) as response:
                rows = json.loads(response.read().decode("utf-8"))
        except urllib.error.URLError as exc:
            raise RuntimeError(f"RabbitMQ management inspection failed: {exc}") from exc

        inspected = []
        for row in rows:
            body = row.get("payload", "")
            try:
                decoded_payload = json.loads(body)
            except json.JSONDecodeError:
                decoded_payload = {"raw": body}
            headers = row.get("properties", {}).get("headers", {}) or {}
            inspected.append({
                "message_id": row.get("properties", {}).get("message_id") or headers.get("message_id"),
                "category": headers.get("failure_category") or classify_payload(decoded_payload),
                "payload": decoded_payload,
                "headers": json_safe(headers),
                "redelivered": row.get("redelivered"),
                "routing_key": row.get("routing_key"),
            })
        return inspected

    def export_to_jsonl(self, output: Path) -> list[dict[str, Any]]:
        output.parent.mkdir(parents=True, exist_ok=True)
        exported = []
        expected = self.depth()
        with output.open("w", encoding="utf-8", newline="\n") as handle:
            for _ in range(expected):
                method, props, body = self.channel.basic_get(queue=self.dlq, auto_ack=False)
                if method is None:
                    raise RuntimeError("RabbitMQ export expected another message but the queue was empty")
                headers = props.headers or {}
                try:
                    payload = json.loads(body.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError):
                    payload = {"raw_base64": base64.b64encode(body).decode("ascii")}
                record = {
                    "message_id": props.message_id or headers.get("message_id"),
                    "headers": json_safe(headers),
                    "category": headers.get("failure_category") or classify_payload(payload),
                    "payload": payload,
                    "routing_key": method.routing_key,
                    "delivery_tag": method.delivery_tag,
                }
                append_jsonl_sync(handle, record)
                self.channel.basic_ack(method.delivery_tag)
                exported.append(record)
        return exported

    def replay_records(
        self,
        records: list[dict[str, Any]],
        predicate: Callable[[dict[str, Any]], bool],
        rate_per_second: float = 5.0,
    ) -> list[str]:
        self.channel.confirm_delivery()
        replayed = []
        delay = 1.0 / rate_per_second if rate_per_second > 0 else 0
        for record in records:
            if not predicate(record):
                continue
            headers = dict(record.get("headers") or {})
            headers.pop("x-death", None)
            body = json.dumps(record["payload"], separators=(",", ":"), sort_keys=True).encode("utf-8")
            self._publish(self.main_queue, body, headers, record["message_id"])
            replayed.append(record["message_id"])
            time.sleep(delay)
        return replayed

    def restore_records(self, records: list[dict[str, Any]], predicate: Callable[[dict[str, Any]], bool]) -> list[str]:
        self.channel.confirm_delivery()
        restored = []
        for record in records:
            if not predicate(record):
                continue
            headers = dict(record.get("headers") or {})
            body = json.dumps(record["payload"], separators=(",", ":"), sort_keys=True).encode("utf-8")
            self._publish(self.dlq, body, headers, record["message_id"])
            restored.append(record["message_id"])
        return restored

    def close(self) -> None:
        if self.connection.is_open:
            self.connection.close()


class SqsLab:
    def __init__(
        self,
        endpoint: str = "http://localstack:4566",
        region: str = "us-east-1",
        main_queue: str = "runbook-orders",
        dlq: str = "runbook-orders-dlq",
    ) -> None:
        self.client = boto3.client(
            "sqs",
            endpoint_url=endpoint,
            region_name=region,
            aws_access_key_id="test",
            aws_secret_access_key="test",
        )
        self.main_queue_name = main_queue
        self.dlq_name = dlq
        self.main_url = ""
        self.dlq_url = ""

    def reset(self) -> None:
        for name in (self.main_queue_name, self.dlq_name):
            try:
                url = self.client.get_queue_url(QueueName=name)["QueueUrl"]
                self.client.delete_queue(QueueUrl=url)
                time.sleep(0.3)
            except ClientError as exc:
                code = exc.response.get("Error", {}).get("Code", "")
                if code not in {"AWS.SimpleQueueService.NonExistentQueue", "QueueDoesNotExist"}:
                    raise
        self.main_url = self.client.create_queue(QueueName=self.main_queue_name)["QueueUrl"]
        self.dlq_url = self.client.create_queue(QueueName=self.dlq_name)["QueueUrl"]

    def seed(self, messages: list[DrillMessage]) -> None:
        for message in messages:
            self.client.send_message(
                QueueUrl=self.dlq_url,
                MessageBody=message.body.decode("utf-8"),
                MessageAttributes={
                    "message_id": {"StringValue": message.id, "DataType": "String"},
                    "failure_category": {"StringValue": message.category, "DataType": "String"},
                    "schema_version": {"StringValue": str(message.schema_version), "DataType": "String"},
                },
            )

    def depth(self, queue_url: str | None = None) -> int:
        url = queue_url or self.dlq_url
        attrs = self.client.get_queue_attributes(
            QueueUrl=url,
            AttributeNames=["ApproximateNumberOfMessages"],
        )["Attributes"]
        return int(attrs.get("ApproximateNumberOfMessages", "0"))

    def inspect(self, limit: int = 10) -> list[dict[str, Any]]:
        response = self.client.receive_message(
            QueueUrl=self.dlq_url,
            MaxNumberOfMessages=min(limit, 10),
            VisibilityTimeout=0,
            WaitTimeSeconds=0,
            AttributeNames=["ApproximateReceiveCount"],
            MessageAttributeNames=["All"],
        )
        rows = []
        for message in response.get("Messages", []):
            payload = json.loads(message["Body"])
            attrs = message.get("MessageAttributes", {})
            rows.append({
                "message_id": attrs.get("message_id", {}).get("StringValue", message["MessageId"]),
                "sqs_message_id": message["MessageId"],
                "category": attrs.get("failure_category", {}).get("StringValue") or classify_payload(payload),
                "payload": payload,
                "approximate_receive_count": message.get("Attributes", {}).get("ApproximateReceiveCount"),
            })
        return rows

    def export_to_jsonl(self, output: Path) -> list[dict[str, Any]]:
        output.parent.mkdir(parents=True, exist_ok=True)
        exported = []
        expected = self.depth()
        with output.open("w", encoding="utf-8", newline="\n") as handle:
            while len(exported) < expected:
                response = self.client.receive_message(
                    QueueUrl=self.dlq_url,
                    MaxNumberOfMessages=min(10, expected - len(exported)),
                    VisibilityTimeout=30,
                    WaitTimeSeconds=0,
                    AttributeNames=["ApproximateReceiveCount"],
                    MessageAttributeNames=["All"],
                )
                messages = response.get("Messages", [])
                if not messages:
                    time.sleep(0.5)
                    continue
                for message in messages:
                    payload = json.loads(message["Body"])
                    attrs = message.get("MessageAttributes", {})
                    record = {
                        "message_id": attrs.get("message_id", {}).get("StringValue", message["MessageId"]),
                        "sqs_message_id": message["MessageId"],
                        "headers": {key: value.get("StringValue") for key, value in attrs.items()},
                        "category": attrs.get("failure_category", {}).get("StringValue") or classify_payload(payload),
                        "payload": payload,
                        "approximate_receive_count": message.get("Attributes", {}).get("ApproximateReceiveCount"),
                    }
                    append_jsonl_sync(handle, record)
                    self.client.delete_message(QueueUrl=self.dlq_url, ReceiptHandle=message["ReceiptHandle"])
                    exported.append(record)
        return exported

    def send_records(
        self,
        records: list[dict[str, Any]],
        queue_url: str,
        predicate: Callable[[dict[str, Any]], bool],
        rate_per_second: float = 5.0,
    ) -> list[str]:
        sent = []
        delay = 1.0 / rate_per_second if rate_per_second > 0 else 0
        for record in records:
            if not predicate(record):
                continue
            attrs = {
                "message_id": {"StringValue": record["message_id"], "DataType": "String"},
                "failure_category": {"StringValue": record["category"], "DataType": "String"},
                "schema_version": {"StringValue": str(record.get("headers", {}).get("schema_version", "2")), "DataType": "String"},
            }
            self.client.send_message(
                QueueUrl=queue_url,
                MessageBody=json.dumps(record["payload"], separators=(",", ":"), sort_keys=True),
                MessageAttributes=attrs,
            )
            sent.append(record["message_id"])
            time.sleep(delay)
        return sent


class KafkaLab:
    def __init__(
        self,
        bootstrap: str = "kafka:9092",
        main_topic: str = "runbook-orders",
        dlq_topic: str = "runbook-orders-dlq",
        replay_group: str = "runbook-replay-drill",
    ) -> None:
        self.bootstrap = bootstrap
        self.main_topic = main_topic
        self.dlq_topic = dlq_topic
        self.replay_group = replay_group
        self.admin = AdminClient({"bootstrap.servers": bootstrap})
        self.producer = Producer({
            "bootstrap.servers": bootstrap,
            "acks": "all",
            "enable.idempotence": True,
        })

    def create_topics(self) -> None:
        topics = [NewTopic(self.main_topic, num_partitions=1, replication_factor=1), NewTopic(self.dlq_topic, num_partitions=1, replication_factor=1)]
        futures = self.admin.create_topics(topics)
        for topic, future in futures.items():
            try:
                future.result(10)
            except KafkaException as exc:
                if "TOPIC_ALREADY_EXISTS" not in str(exc):
                    raise

    def seed(self, messages: list[DrillMessage]) -> None:
        self.create_topics()
        for message in messages:
            headers = [(key, value.encode("utf-8")) for key, value in message.headers.items()]
            self.producer.produce(
                self.dlq_topic,
                key=message.key.encode("utf-8"),
                value=message.body,
                headers=headers,
            )
        self.producer.flush(15)

    def _consumer(self, group_id: str) -> Consumer:
        return Consumer({
            "bootstrap.servers": self.bootstrap,
            "group.id": group_id,
            "enable.auto.commit": False,
            "auto.offset.reset": "earliest",
            "session.timeout.ms": 10000,
        })

    def _end_offset(self, topic: str, partition: int = 0) -> int:
        consumer = self._consumer(f"runbook-offset-probe-{int(time.time() * 1000)}")
        try:
            tp = TopicPartition(topic, partition)
            _, end = consumer.get_watermark_offsets(tp, timeout=10)
            return int(end)
        finally:
            consumer.close()

    def retained_records(self, topic: str | None = None) -> int:
        return self._end_offset(topic or self.dlq_topic)

    def inspect(self, limit: int = 20) -> list[dict[str, Any]]:
        consumer = self._consumer(f"runbook-inspect-{int(time.time() * 1000)}")
        rows = []
        try:
            consumer.subscribe([self.dlq_topic])
            deadline = time.time() + 15
            while len(rows) < min(limit, self.retained_records()) and time.time() < deadline:
                msg = consumer.poll(1.0)
                if msg is None:
                    continue
                if msg.error():
                    raise RuntimeError(f"Kafka inspect error: {msg.error()}")
                rows.append(self._record_from_message(msg))
        finally:
            consumer.close()
        return rows

    def _record_from_message(self, msg) -> dict[str, Any]:
        payload = json.loads(msg.value().decode("utf-8"))
        headers = {key: value.decode("utf-8") if isinstance(value, bytes) else str(value) for key, value in (msg.headers() or [])}
        return {
            "message_id": headers.get("message_id") or (msg.key().decode("utf-8") if msg.key() else None),
            "headers": headers,
            "category": headers.get("failure_category") or classify_payload(payload),
            "payload": payload,
            "partition": msg.partition(),
            "offset": msg.offset(),
        }

    def export_to_jsonl(self, output: Path) -> list[dict[str, Any]]:
        rows = self.inspect(limit=self.retained_records())
        write_jsonl(output, rows)
        return rows

    def process_next(self, count: int, action: str, rate_per_second: float = 5.0) -> list[str]:
        consumer = self._consumer(self.replay_group)
        processed: list[str] = []
        errors: list[str] = []
        delay = 1.0 / rate_per_second if rate_per_second > 0 else 0
        try:
            consumer.subscribe([self.dlq_topic])
            deadline = time.time() + 30
            while len(processed) < count and time.time() < deadline:
                msg = consumer.poll(1.0)
                if msg is None:
                    continue
                if msg.error():
                    if msg.error().code() == KafkaError._PARTITION_EOF:
                        continue
                    raise RuntimeError(f"Kafka replay consume error: {msg.error()}")

                record = self._record_from_message(msg)
                if action == "replay":
                    def callback(err, _msg, record_id=record["message_id"]):
                        if err is not None:
                            errors.append(f"{record_id}: {err}")

                    self.producer.produce(
                        self.main_topic,
                        key=msg.key(),
                        value=msg.value(),
                        headers=msg.headers(),
                        on_delivery=callback,
                    )
                    self.producer.flush(15)
                    if errors:
                        raise RuntimeError("Kafka produce failed before commit: " + "; ".join(errors))
                elif action != "discard":
                    raise ValueError(f"unsupported Kafka process action: {action}")

                consumer.commit(message=msg, asynchronous=False)
                processed.append(record["message_id"])
                time.sleep(delay)
        finally:
            consumer.close()
        if len(processed) != count:
            raise RuntimeError(f"Kafka expected to process {count} messages, processed {len(processed)}")
        return processed

    def replay_lag(self) -> int:
        last_error: Exception | None = None
        for _ in range(12):
            consumer = self._consumer(self.replay_group)
            try:
                tp = TopicPartition(self.dlq_topic, 0)
                committed = consumer.committed([tp], timeout=10)[0].offset
                if committed < 0:
                    committed = 0
                return self._end_offset(self.dlq_topic) - committed
            except KafkaException as exc:
                last_error = exc
                time.sleep(1)
            finally:
                consumer.close()
        raise RuntimeError("Kafka group coordinator did not become ready") from last_error


def predicate_for_disposition(disposition: str) -> Callable[[dict[str, Any]], bool]:
    return lambda record: disposition_for(record.get("category", "unknown")) == disposition
