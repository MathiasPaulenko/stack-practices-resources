"""Publish the canonical OrderPlaced batch to Kafka."""
import json
import sys

from kafka import KafkaProducer

from order_events import build_batch, dumps

TOPIC = "orders.placed"


def create_producer(bootstrap_servers="127.0.0.1:9092"):
    return KafkaProducer(
        bootstrap_servers=[bootstrap_servers],
        key_serializer=lambda key: key.encode("utf-8"),
        value_serializer=lambda event: dumps(event).encode("utf-8"),
        acks="all",
        retries=5,
        max_in_flight_requests_per_connection=1,
    )


def publish_order_batch(bootstrap_servers="127.0.0.1:9092", topic=TOPIC):
    producer = create_producer(bootstrap_servers)
    try:
        for event in build_batch():
            metadata = producer.send(
                topic,
                key=event["subject"],
                value=event,
            ).get(timeout=10)
            print(json.dumps({
                "id": event["id"],
                "key": event["subject"],
                "partition": metadata.partition,
                "offset": metadata.offset,
            }, sort_keys=True))
    finally:
        producer.close()


if __name__ == "__main__":
    publish_order_batch(*(sys.argv[1:] or []))
