#!/usr/bin/env python3
"""One consumer-group member for the rebalance drill.

The process appends timestamped JSONL events. The orchestrator starts two
members, then adds a third and compares classic with KIP-848 consumer groups.
"""

import argparse
import json
import time
from pathlib import Path

from confluent_kafka import Consumer, KafkaError


def write_event(handle, event):
    handle.write(json.dumps(event, sort_keys=True) + "\n")
    handle.flush()


def partitions_payload(partitions):
    return [{"topic": item.topic, "partition": item.partition} for item in partitions]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--protocol", choices=["classic", "consumer"], required=True)
    parser.add_argument("--group", required=True)
    parser.add_argument("--topic", required=True)
    parser.add_argument("--member", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--bootstrap", required=True)
    args = parser.parse_args()

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    member = int(args.member)

    conf = {
        "bootstrap.servers": args.bootstrap,
        "group.id": args.group,
        "group.protocol": args.protocol,
        "client.id": f"rebalance-{args.protocol}-{member}",
        "enable.auto.commit": False,
        "auto.offset.reset": "latest",
    }
    if args.protocol == "classic":
        conf["partition.assignment.strategy"] = "range"
        conf["session.timeout.ms"] = 10000

    consumer = Consumer(conf)

    with output.open("a", encoding="utf-8", buffering=1) as handle:
        def base(event_type):
            return {
                "type": event_type,
                "epoch": time.time(),
                "member": member,
                "protocol": args.protocol,
                "group": args.group,
            }

        def on_assign(assigned_consumer, partitions):
            write_event(handle, {**base("assign"), "partitions": partitions_payload(partitions)})

        def on_revoke(revoked_consumer, partitions):
            write_event(handle, {**base("revoke"), "partitions": partitions_payload(partitions)})

        def on_lost(lost_consumer, partitions):
            write_event(handle, {**base("lost"), "partitions": partitions_payload(partitions)})

        subscribe_kwargs = {"on_assign": on_assign, "on_revoke": on_revoke}
        try:
            consumer.subscribe([args.topic], **subscribe_kwargs)
        except TypeError:
            consumer.subscribe([args.topic], on_assign=on_assign, on_revoke=on_revoke)

        write_event(handle, base("started"))
        while True:
            msg = consumer.poll(0.05)
            if msg is None:
                continue
            if msg.error():
                if msg.error().code() == KafkaError._PARTITION_EOF:
                    continue
                write_event(handle, {**base("error"), "error": str(msg.error())})
                continue
            raw_value = msg.value() or b"{}"
            try:
                payload = json.loads(raw_value.split(b"|", 1)[0].decode("utf-8"))
                seq = payload.get("seq")
            except Exception:
                seq = None
            write_event(
                handle,
                {
                    **base("consume"),
                    "seq": seq,
                    "partition": msg.partition(),
                    "offset": msg.offset(),
                },
            )


if __name__ == "__main__":
    main()
