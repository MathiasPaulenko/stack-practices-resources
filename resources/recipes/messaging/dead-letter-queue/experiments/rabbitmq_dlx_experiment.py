"""Run the RabbitMQ quorum dead-letter experiment."""
import json
import subprocess
import time
from pathlib import Path

import pika

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "rabbitmq-result.json"
MAIN_QUEUE = "lab.orders"
DLX = "lab.orders.dlx"
DLQ = "lab.orders.dlq"
PAYLOAD = (ROOT / "fixtures" / "poison-order.json").read_bytes()


def run(cmd: list[str]) -> str:
    return subprocess.run(cmd, check=True, capture_output=True, text=True).stdout.strip()


def declare_policy() -> None:
    policy = json.dumps({
        "dead-letter-exchange": DLX,
        "dead-letter-routing-key": DLQ,
        "delivery-limit": 3,
    })
    run([
        "docker", "compose", "exec", "-T", "rabbitmq",
        "rabbitmqctl", "set_policy", "lab-dlx", "^lab\\.orders$", policy,
        "--apply-to", "queues",
    ])


def main() -> None:
    declare_policy()
    connection = pika.BlockingConnection(pika.ConnectionParameters("localhost", heartbeat=30))
    channel = connection.channel()
    channel.exchange_declare(exchange=DLX, exchange_type="direct", durable=True)
    channel.queue_declare(queue=DLQ, durable=True, arguments={"x-queue-type": "quorum"})
    channel.queue_bind(queue=DLQ, exchange=DLX, routing_key=DLQ)
    channel.queue_declare(queue=MAIN_QUEUE, durable=True, arguments={"x-queue-type": "quorum"})
    channel.queue_purge(MAIN_QUEUE)
    channel.queue_purge(DLQ)

    channel.basic_publish(
        exchange="",
        routing_key=MAIN_QUEUE,
        body=PAYLOAD,
        properties=pika.BasicProperties(
            delivery_mode=2,
            content_type="application/json",
            message_id="lab-poison-rabbitmq-001",
        ),
    )

    deliveries = []
    dlq_message = None
    deadline = time.time() + 15
    while time.time() < deadline and dlq_message is None:
        method, props, body = channel.basic_get(queue=MAIN_QUEUE, auto_ack=False)
        if method is not None:
            headers = props.headers or {}
            deliveries.append({
                "delivery": len(deliveries) + 1,
                "redelivered": bool(method.redelivered),
                "x_delivery_count": headers.get("x-delivery-count"),
                "action": "basic_reject(requeue=True)",
            })
            channel.basic_reject(delivery_tag=method.delivery_tag, requeue=True)

        dlq_method, dlq_props, dlq_body = channel.basic_get(queue=DLQ, auto_ack=True)
        if dlq_method is not None:
            dlq_message = (dlq_method, dlq_props, dlq_body)
            break
        time.sleep(0.35)

    if dlq_message is None:
        connection.close()
        raise RuntimeError(f"message did not reach {DLQ}; deliveries={deliveries}")

    method, props, body = dlq_message
    headers = props.headers or {}
    result = {
        "broker": "RabbitMQ",
        "mode": "quorum queue + policy DLX",
        "input_file": "fixtures/poison-order.json",
        "trigger": "delivery count reached policy delivery-limit=3",
        "deliveries_observed": len(deliveries),
        "delivery_outcomes": deliveries,
        "dlq_message": {
            "message_id": props.message_id,
            "routing_key": method.routing_key,
            "x_death": headers.get("x-death"),
            "x_first_death_queue": headers.get("x-first-death-queue"),
            "x_first_death_reason": headers.get("x-first-death-reason"),
            "payload": body.decode(),
        },
        "broker_moves_message": True,
        "payload_copied": True,
        "ordering_note": "the dead-lettered message leaves the quorum queue sequence; replay appends it when republished",
    }
    OUT.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    connection.close()
    print(json.dumps({"status": "ok", "deliveries": len(deliveries), "reason": result["dlq_message"]["x_first_death_reason"]}))


if __name__ == "__main__":
    main()
