#!/usr/bin/env python3
"""Manual-commit consumer smoke test for the companion lab."""

import json
import os
import time
import uuid

from confluent_kafka import Consumer, KafkaException

BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "localhost:29092,localhost:29093,localhost:29094")
TOPIC = os.environ.get("KAFKA_TOPIC", "orders")
GROUP = os.environ.get("KAFKA_GROUP", f"order-processor-smoke-{uuid.uuid4().hex[:8]}")


def main():
    consumer = Consumer(
        {
            "bootstrap.servers": BOOTSTRAP,
            "group.id": GROUP,
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
            "fetch.min.bytes": 1024,
            "fetch.wait.max.ms": 500,
            "max.poll.interval.ms": 300000,
            "client.id": "companion-consumer-tuning",
        }
    )
    consumer.subscribe([TOPIC])
    processed = 0
    try:
        deadline = time.monotonic() + 10
        while processed < 10 and time.monotonic() < deadline:
            msg = consumer.poll(1)
            if msg is None:
                continue
            if msg.error():
                raise KafkaException(msg.error())
            payload = json.loads(msg.value().decode("utf-8"))
            print(f"processing order={payload['order_id']} partition={msg.partition()} offset={msg.offset()}")
            consumer.commit(message=msg, asynchronous=False)
            processed += 1
    finally:
        consumer.close()
    print(f"consumer smoke test passed: {processed} messages processed and committed")
    return 0 if processed else 1


if __name__ == "__main__":
    raise SystemExit(main())
