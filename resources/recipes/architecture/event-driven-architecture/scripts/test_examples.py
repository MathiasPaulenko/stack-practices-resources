#!/usr/bin/env python3
"""Smoke-test the standalone examples that the page inlines."""
import json
import os
import subprocess
import sys
import time
import warnings
from pathlib import Path

import pika

warnings.filterwarnings(
    "ignore",
    message="BlockingConnection is deprecated.*",
    category=DeprecationWarning,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from order_events import build_order_placed, dumps  # noqa: E402


def run(command, env=None):
    result = subprocess.run(
        command,
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(command)} failed: {result.stderr.strip()}")
    return result.stdout.strip()


def smoke_rabbitmq_consumer():
    event = build_order_placed("order-smoke", 1, "customer-smoke", 100)
    connection = pika.BlockingConnection(pika.URLParameters("amqp://localhost"))
    channel = connection.channel()
    channel.exchange_declare(exchange="orders.dlx", exchange_type="fanout", durable=True)
    channel.queue_declare(
        queue="inventory.q",
        durable=True,
        arguments={
            "x-dead-letter-exchange": "orders.dlx",
            "x-dead-letter-routing-key": "inventory.poison",
        },
    )
    channel.queue_purge("inventory.q")
    channel.basic_publish(
        exchange="",
        routing_key="inventory.q",
        body=dumps(event).encode("utf-8"),
        properties=pika.BasicProperties(content_type="application/json", delivery_mode=2),
    )
    connection.close()

    output = run(["node", "rabbitmq_consumer.mjs", "--once"])
    rows = [json.loads(line) for line in output.splitlines() if line.startswith("{")]
    if not rows or rows[0]["id"] != "order-smoke-1" or rows[0]["outcome"] != "reserved":
        raise AssertionError(f"unexpected RabbitMQ consumer output: {output}")


def smoke_eventbridge_producer():
    env = os.environ.copy()
    env["LOCALSTACK_ENDPOINT"] = "http://localhost:4566"
    output = run(["node", "eventbridge_producer.mjs"], env=env)
    row = json.loads(output.splitlines()[-1])
    if not row.get("eventId"):
        raise AssertionError(f"EventBridge producer returned no event id: {output}")


def main():
    smoke_rabbitmq_consumer()
    smoke_eventbridge_producer()
    print("standalone JavaScript examples passed")


if __name__ == "__main__":
    main()
