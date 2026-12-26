"""Selective DLQ replay utility exercised by the runbook drill.

The file-based RabbitMQ/SQS commands expect the JSONL export produced before any
mutating operation. Kafka uses consumer-group commits as its resume state.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

from dlq_ops import KafkaLab, RabbitMqLab, SqsLab, disposition_for, read_jsonl


def input_fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_state(path: Path | None, fingerprint: str) -> set[str]:
    if path is None or not path.exists():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("input_sha256") != fingerprint:
        raise ValueError("state file does not match the input export; refusing to resume")
    return set(data.get("completed", []))


def save_state(path: Path | None, completed: set[str], fingerprint: str) -> None:
    if path is None:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"input_sha256": fingerprint, "completed": sorted(completed)}
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def select_records(records: list[dict[str, Any]], args: argparse.Namespace) -> list[dict[str, Any]]:
    categories = {item.strip() for item in args.categories.split(",") if item.strip()}
    selected = []
    for record in records:
        category = record.get("category", "unknown")
        disposition = disposition_for(category)
        if categories and category not in categories:
            continue
        if args.disposition and disposition != args.disposition:
            continue
        if record.get("message_id") in args.completed:
            continue
        selected.append(record)
        if len(selected) >= args.batch_size:
            break
    return selected


def print_plan(records: list[dict[str, Any]], dry_run: bool) -> None:
    mode = "dry-run" if dry_run else "execute"
    print(f"{mode}: {len(records)} message(s) selected")
    for record in records:
        print(f"- {record['message_id']} category={record.get('category', 'unknown')} disposition={disposition_for(record.get('category', 'unknown'))}")


def cmd_classify(args: argparse.Namespace) -> int:
    records = read_jsonl(Path(args.input))
    counts: dict[str, dict[str, int]] = {}
    for record in records:
        category = record.get("category", "unknown")
        disposition = disposition_for(category)
        bucket = counts.setdefault(category, {"messages": 0, "replay": 0, "discard": 0, "hold": 0})
        bucket["messages"] += 1
        bucket[disposition] += 1
    print(json.dumps(counts, indent=2, sort_keys=True))
    return 0


def cmd_rabbitmq_replay(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    records = read_jsonl(input_path)
    fingerprint = input_fingerprint(input_path)
    args.completed = load_state(Path(args.state_file), fingerprint) if args.state_file else set()
    selected = select_records(records, args)
    print_plan(selected, args.dry_run)
    if args.dry_run or not selected:
        return 0

    rabbit = RabbitMqLab(host=args.host, user=args.user, password=args.password, main_queue=args.target_queue, dlq=args.source_queue)
    try:
        published = rabbit.replay_records(
            records,
            lambda record: record["message_id"] in {item["message_id"] for item in selected},
            rate_per_second=args.rate_per_second,
        )
    finally:
        rabbit.close()
    completed = set(args.completed) | set(published)
    save_state(Path(args.state_file), completed, fingerprint)
    print(f"published {len(published)} message(s); state file updated")
    return 0


def cmd_sqs_replay(args: argparse.Namespace) -> int:
    input_path = Path(args.input)
    records = read_jsonl(input_path)
    fingerprint = input_fingerprint(input_path)
    args.completed = load_state(Path(args.state_file), fingerprint) if args.state_file else set()
    selected = select_records(records, args)
    print_plan(selected, args.dry_run)
    if args.dry_run or not selected:
        return 0

    sqs = SqsLab(endpoint=args.endpoint, main_queue=args.target_queue, dlq=args.source_queue)
    sqs.main_url = args.target_queue_url
    sqs.dlq_url = args.source_queue_url
    sent = sqs.send_records(
        records,
        args.target_queue_url,
        lambda record: record["message_id"] in {item["message_id"] for item in selected},
        rate_per_second=args.rate_per_second,
    )
    completed = set(args.completed) | set(sent)
    save_state(Path(args.state_file), completed, fingerprint)
    print(f"sent {len(sent)} message(s); state file updated")
    return 0


def cmd_kafka_replay(args: argparse.Namespace) -> int:
    kafka = KafkaLab(bootstrap=args.bootstrap, main_topic=args.target_topic, dlq_topic=args.source_topic, replay_group=args.group_id)
    if args.dry_run:
        consumer = kafka._consumer(args.group_id)
        preview = []
        try:
            consumer.subscribe([args.source_topic])
            deadline = time.time() + args.timeout
            while len(preview) < args.count and time.time() < deadline:
                msg = consumer.poll(1.0)
                if msg is None or msg.error():
                    continue
                preview.append(kafka._record_from_message(msg))
        finally:
            consumer.close()
        print_plan(preview, True)
        return 0

    processed = kafka.process_next(args.count, args.action, rate_per_second=args.rate_per_second)
    print(f"{args.action}: {len(processed)} message(s): {', '.join(processed)}")
    return 0


def add_selection_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--input", required=True, help="JSONL export file")
    parser.add_argument("--categories", default="", help="Comma-separated failure categories to include")
    parser.add_argument("--disposition", choices=["replay", "discard", "hold"], default=None)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--state-file", default="", help="JSON file used to skip already completed message ids")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Classify and selectively replay exported DLQ messages")
    subparsers = parser.add_subparsers(dest="command", required=True)

    classify = subparsers.add_parser("classify")
    classify.add_argument("--input", required=True)
    classify.set_defaults(func=cmd_classify)

    rabbit = subparsers.add_parser("rabbitmq-replay")
    add_selection_args(rabbit)
    rabbit.add_argument("--host", default="rabbitmq")
    rabbit.add_argument("--user", default="admin")
    rabbit.add_argument("--password", default="admin")
    rabbit.add_argument("--source-queue", default="runbook.orders.dlq")
    rabbit.add_argument("--target-queue", default="runbook.orders")
    rabbit.add_argument("--rate-per-second", type=float, default=5.0)
    rabbit.add_argument("--dry-run", action="store_true")
    rabbit.set_defaults(func=cmd_rabbitmq_replay)

    sqs = subparsers.add_parser("sqs-replay")
    add_selection_args(sqs)
    sqs.add_argument("--endpoint", default="http://localstack:4566")
    sqs.add_argument("--source-queue", default="runbook-orders-dlq")
    sqs.add_argument("--target-queue", default="runbook-orders")
    sqs.add_argument("--source-queue-url", required=True)
    sqs.add_argument("--target-queue-url", required=True)
    sqs.add_argument("--rate-per-second", type=float, default=5.0)
    sqs.add_argument("--dry-run", action="store_true")
    sqs.set_defaults(func=cmd_sqs_replay)

    kafka = subparsers.add_parser("kafka-replay")
    kafka.add_argument("--bootstrap", default="kafka:9092")
    kafka.add_argument("--source-topic", default="runbook-orders-dlq")
    kafka.add_argument("--target-topic", default="runbook-orders")
    kafka.add_argument("--group-id", default="runbook-replay-drill")
    kafka.add_argument("--action", choices=["replay", "discard"], default="replay")
    kafka.add_argument("--count", type=int, default=1)
    kafka.add_argument("--rate-per-second", type=float, default=5.0)
    kafka.add_argument("--timeout", type=int, default=15)
    kafka.add_argument("--dry-run", action="store_true")
    kafka.set_defaults(func=cmd_kafka_replay)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if hasattr(args, "state_file") and not args.state_file:
        args.state_file = None
    try:
        return int(args.func(args))
    except ValueError as exc:
        parser.exit(2, f"error: {exc}\n")


if __name__ == "__main__":
    sys.exit(main())
