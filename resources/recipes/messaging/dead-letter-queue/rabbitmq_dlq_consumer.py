"""Small standalone RabbitMQ DLX consumer example using pika.

The reproducible quorum-queue experiment lives in experiments/rabbitmq_dlx_experiment.py.
This file shows the simpler argument-based wiring for a single broker example.
Requires: pip install pika
"""

import json

import pika


class UnrecoverableError(Exception):
    """Raised when a message can never succeed."""


def process_order(body: bytes) -> None:
    order = json.loads(body)
    if order.get("order_id") is None:
        raise UnrecoverableError("order_id is required")
    # Replace this branch with the real handler.


def main() -> None:
    connection = pika.BlockingConnection(pika.ConnectionParameters("localhost"))
    channel = connection.channel()

    channel.exchange_declare(exchange="orders.dlx", exchange_type="direct", durable=True)
    channel.queue_declare(queue="orders-dlq", durable=True)
    channel.queue_bind(queue="orders-dlq", exchange="orders.dlx", routing_key="failed")

    # x-args are fine for a fixed example. Prefer a RabbitMQ policy when the
    # dead-letter wiring must change without recreating the queue.
    args = {
        "x-dead-letter-exchange": "orders.dlx",
        "x-dead-letter-routing-key": "failed",
    }
    channel.queue_declare(queue="orders", durable=True, arguments=args)

    def handle_message(ch, method, properties, body):
        try:
            process_order(body)
            ch.basic_ack(delivery_tag=method.delivery_tag)
        except UnrecoverableError:
            ch.basic_reject(delivery_tag=method.delivery_tag, requeue=False)
        except json.JSONDecodeError:
            ch.basic_reject(delivery_tag=method.delivery_tag, requeue=False)

    channel.basic_consume(queue="orders", on_message_callback=handle_message)
    channel.start_consuming()


if __name__ == "__main__":
    main()
