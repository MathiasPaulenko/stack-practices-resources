#!/usr/bin/env python3
"""Minimal idempotent producer used to smoke-test the lab's production settings."""

import json
import os
import sys

from confluent_kafka import Producer

BOOTSTRAP = os.environ.get("KAFKA_BOOTSTRAP", "localhost:29092,localhost:29093,localhost:29094")
TOPIC = os.environ.get("KAFKA_TOPIC", "orders")


def main():
    producer = Producer(
        {
            "bootstrap.servers": BOOTSTRAP,
            "acks": "all",
            "enable.idempotence": True,
            "delivery.timeout.ms": 20000,
            "request.timeout.ms": 2000,
            "linger.ms": 10,
            "batch.size": 65536,
            "compression.type": "lz4",
            "client.id": "companion-producer-tuning",
        }
    )
    failures = []

    def delivered(err, msg):
        if err is not None:
            failures.append(str(err))
        else:
            print(f"acked topic={msg.topic()} partition={msg.partition()} offset={msg.offset()}")

    for order_id in range(10):
        payload = {"order_id": order_id, "event_type": "created", "source": "companion-smoke"}
        producer.produce(
            TOPIC,
            key=str(order_id).encode("utf-8"),
            value=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
            on_delivery=delivered,
        )
        producer.poll(0)
    producer.flush(20)
    if failures:
        print("failed deliveries:", failures, file=sys.stderr)
        return 1
    print("producer smoke test passed: 10/10 writes acknowledged")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
