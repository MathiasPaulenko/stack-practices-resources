"""Run the multi-broker DLQ operations drill and produce the evidence artifacts."""
from __future__ import annotations

import json
import os
import time
from datetime import date
from pathlib import Path
from typing import Any

from dlq_ops import (
    KafkaLab,
    RabbitMqLab,
    SqsLab,
    count_dispositions,
    disposition_for,
    evidence_required_for,
    load_fixtures,
    predicate_for_disposition,
    read_jsonl,
    summarize_categories,
    write_jsonl,
)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
EXPORTS = ROOT / "exports"
EXAMPLES = ROOT / "examples"


class DrillRecorder:
    def __init__(self) -> None:
        self.started = time.monotonic()
        self.events: list[dict[str, Any]] = []

    def elapsed_ms(self) -> int:
        return round((time.monotonic() - self.started) * 1000)

    def event(self, phase: str, broker: str, action: str, message_id: str | None = None, category: str | None = None, result: str = "ok", **details: Any) -> None:
        event = {
            "elapsed_ms": self.elapsed_ms(),
            "phase": phase,
            "broker": broker,
            "action": action,
            "result": result,
        }
        if message_id is not None:
            event["message_id"] = message_id
        if category is not None:
            event["category"] = category
        if details:
            event["details"] = details
        self.events.append(event)

    def write(self) -> None:
        RESULTS.mkdir(parents=True, exist_ok=True)
        with (RESULTS / "run-events.jsonl").open("w", encoding="utf-8", newline="\n") as handle:
            for event in self.events:
                handle.write(json.dumps(event, sort_keys=True, separators=(",", ":")) + "\n")


def matching(records: list[dict[str, Any]], disposition: str) -> list[dict[str, Any]]:
    return [record for record in records if disposition_for(record["category"]) == disposition]


def by_index(records: list[dict[str, Any]], index: int) -> dict[str, Any]:
    return records[index]


def render_triage_summary(summary: dict[str, Any], fixtures: list[Any], output: Path) -> None:
    dispositions = count_dispositions(fixtures)
    replay_ids = [message.id for message in fixtures if disposition_for(message.category) == "replay"]
    discard_ids = [message.id for message in fixtures if disposition_for(message.category) == "discard"]
    hold_ids = [message.id for message in fixtures if disposition_for(message.category) == "hold"]
    lines = [
        "DLQ operations drill — triage summary",
        "",
        f"Backlog per broker at detection: {len(fixtures)} messages",
        f"Disposition after classification: {dispositions['replay']} replay, {dispositions['discard']} discard, {dispositions['hold']} hold",
        "",
        "Categories observed:",
    ]
    for category, counts in sorted(summary.items()):
        lines.append(
            f"- {category}: {counts['messages']} message(s) -> "
            f"replay={counts['replay']}, discard={counts['discard']}, hold={counts['hold']}"
        )
    lines.extend([
        "",
        f"Canary replay: {replay_ids[0]}",
        f"Batch replay: {', '.join(replay_ids[1:])}",
        f"Documented discard: {', '.join(discard_ids)}",
        f"Held for provider-state check: {', '.join(hold_ids)}",
    ])
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def render_filled_examples(summary: dict[str, Any]) -> None:
    EXAMPLES.mkdir(parents=True, exist_ok=True)
    incident = """# DLQ Incident Card — DLQ-2026-12-26-drill

## Scope

- Queue/topic: RabbitMQ `runbook.orders.dlq`, Kafka `runbook-orders-dlq`, SQS `runbook-orders-dlq` / local Docker drill
- Alert opened at: drill start
- Incident owner: on-call messaging engineer; backup owner: service owner
- Consumer/service owner: orders team
- Severity: sev3 because the backlog is controlled and no live traffic is blocked
- Triage timebox: 30 minutes
- Related deploy/config change: consumer fix `orders-consumer-2.4.1`

## Immediate containment

- [x] Pause or cap automated redrive. Do not delete or bulk-replay before classification.
- [x] Record current backlog, oldest message age, consumer lag, and downstream health.
- [x] Inspect a sample without mutating the backlog where the broker permits it.
- [x] Export or snapshot the backlog before any destructive RabbitMQ/SQS operation.

## Classification

| Group | Count | Failure category | Example message ids | Proposed disposition | Evidence required |
| --- | ---: | --- | --- | --- | --- |
| A | 1 | transient_outage | ord-1001 | replay | payments API health check passed |
| B | 1 | schema_mismatch_fixed | ord-1002 | replay | orders-consumer-2.4.1 deployed |
| C | 1 | poison_payload | ord-1003 | discard | producer contract violation linked |
| D | 1 | superseded_event | ord-1004 | discard | newer event evt-9918 recorded |
| E | 1 | business_rejection | ord-1005 | discard | fraud rejection accepted by owner |
| F | 1 | duplicate_risk | ord-1006 | hold | provider capture state unknown |

## Replay gates

- [x] Root cause fixed or dependency recovered: drill fixture marks outage recovered and schema fix deployed
- [x] Consumer version/deploy that will process replayed messages: orders-consumer-2.4.1
- [x] Idempotency or deduplication covers the replay window: drill consumer keys by order id
- [x] Ordering impact accepted for affected keys: yes; one message per key in this drill
- [x] Messages are still business-relevant: ord-1001 and ord-1002 only
- [x] Replay approver: service owner

## Execution record

| Phase | Size/rate | Started | Finished | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| Canary | 1 message @ 5 msg/s max | drill | drill | pass | results/run-events.jsonl |
| Batch 1 | 1 message @ 5 msg/s max | drill | drill | pass | results/run-events.jsonl |

## Stop conditions

Stop replay and return to triage if any of these occur:

- New dead-letter arrivals increase instead of decreasing.
- Downstream error rate, latency, or saturation crosses the approved threshold.
- A duplicate side effect or ordering violation is observed.
- A message class appears that was not present in the approved classification.

## Closeout

- Final actionable backlog: 1; remaining ids/categories: ord-1006 / duplicate_risk
- Discarded messages archived at: exports/
- Held messages owner and review deadline: payments owner, next business day
- Downstream state verified by: source queue/topic contains ord-1001 and ord-1002
- Decision record: examples/decision-record-filled.md
- Closed by/at: drill harness, measurement date in results/run-summary.json
"""
    decision = """# DLQ Decision Record — DLQ-2026-12-26-drill

## Context

- Broker/object: RabbitMQ `runbook.orders.dlq`; Kafka `runbook-orders-dlq`; SQS `runbook-orders-dlq`
- Backlog at triage: 6 messages per broker; oldest: drill fixture age
- Consumer version at failure: orders-consumer-2.3.9 / payments-consumer-3.1.2
- Consumer version at replay: orders-consumer-2.4.1
- Export/snapshot: exports/rabbitmq-backlog.jsonl, exports/sqs-backlog.jsonl, exports/kafka-backlog.jsonl

## Message groups

| Group | Message ids | Category | Disposition | Why this is safe | Evidence |
| --- | --- | --- | --- | --- | --- |
| A | ord-1001 | transient_outage | replay | Dependency recovered; idempotency key is order id | payments health check in drill assumptions |
| B | ord-1002 | schema_mismatch_fixed | replay | Fixed consumer is deployed before replay | orders-consumer-2.4.1 |
| C | ord-1003 | poison_payload | discard | Producer contract violation cannot be repaired by consumer replay | fixture error metadata |
| D | ord-1004 | superseded_event | discard | evt-9918 already applied newer inventory state | fixture superseded_by field |
| E | ord-1005 | business_rejection | discard | Fraud decision is a business outcome, not a transport failure | fixture error metadata |
| F | ord-1006 | duplicate_risk | hold | Provider capture state is unknown; replay may double-charge | payments owner review required |

## Replay authorization

- Approved by: service owner
- Approval time: drill start
- Maximum batch size: 1 after canary in this small drill
- Maximum rate: 5 messages/second
- Canary required: yes
- Stop conditions copied from incident card: yes

## Result

- Canary result: pass; evidence: results/run-events.jsonl
- Batch replay result: pass; evidence: results/run-events.jsonl
- Messages replayed: 2
- Messages discarded: 3; archive: exports/
- Messages held: 1; owner: payments owner; review deadline: next business day
- Final verification: RabbitMQ/SQS DLQ depth 1; Kafka replay lag 1; source queue/topic contains 2 replayed messages

## Follow-up

- Root cause owner: orders team and payments team
- Preventive action: validate producer contract before publish; check provider state before replaying capture requests
- Detection improvement: alert on actionable backlog and oldest message age, not raw retained offset
- Review completed at: drill end
"""
    (EXAMPLES / "incident-card-filled.md").write_text(incident, encoding="utf-8")
    (EXAMPLES / "decision-record-filled.md").write_text(decision, encoding="utf-8")


def preserve_or_create_methodology() -> dict[str, Any]:
    summary_path = RESULTS / "run-summary.json"
    if summary_path.exists():
        try:
            existing = json.loads(summary_path.read_text(encoding="utf-8"))
            measured_at = existing.get("methodology", {}).get("measuredAt")
            if measured_at:
                return existing["methodology"]
        except json.JSONDecodeError:
            pass
    return {
        "measuredAt": date.today().isoformat(),
        "environment": "Docker Compose; runner python:3.12-slim; brokers on an isolated compose network",
        "brokerImages": {
            "rabbitmq": "rabbitmq:4.4.1-management-alpine",
            "kafka": "apache/kafka:4.4.0",
            "sqs": "localstack/localstack:4.11.1",
        },
        "caveats": [
            "SQS behavior is exercised against LocalStack; AWS-native redrive semantics are documented separately.",
            "Kafka DLQ topics retain replayed/discarded records; replay progress is measured by consumer-group lag, not topic size.",
            "RabbitMQ and SQS selective replay uses an export file because neither broker offers selective destructive replay.",
        ],
    }


def main() -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    EXPORTS.mkdir(parents=True, exist_ok=True)
    recorder = DrillRecorder()
    fixtures = load_fixtures()
    classifications = count_dispositions(fixtures)
    category_summary = summarize_categories(fixtures)
    total_messages = len(fixtures)

    rabbit = RabbitMqLab()
    sqs = SqsLab()
    kafka = KafkaLab()
    phase_marks: list[dict[str, Any]] = []

    try:
        sqs.reset()
        rabbit.seed(fixtures)
        sqs.seed(fixtures)
        kafka.seed(fixtures)
        for message in fixtures:
            recorder.event("seed", "all", "seed", message.id, message.category)
        phase_marks.append({"phase": "detect", "unresolved": total_messages, "rabbitmq_visible": rabbit.depth(), "sqs_visible": sqs.depth(), "kafka_retained": kafka.retained_records(), "kafka_actionable_lag": kafka.replay_lag()})

        inspections = {
            "rabbitmq": rabbit.inspect(limit=20),
            "sqs": sqs.inspect(limit=10),
            "kafka": kafka.inspect(limit=20),
        }
        (RESULTS / "triage-inspection.json").write_text(json.dumps(inspections, indent=2, sort_keys=True), encoding="utf-8")
        for broker, rows in inspections.items():
            recorder.event("inspect", broker, "inspect", result="ok", messages=len(rows), categories=sorted({row["category"] for row in rows}))
        phase_marks.append({"phase": "inspect", "unresolved": total_messages, "rabbitmq_visible": rabbit.depth(), "sqs_visible": sqs.depth(), "kafka_retained": kafka.retained_records(), "kafka_actionable_lag": kafka.replay_lag()})

        rabbit_export = rabbit.export_to_jsonl(EXPORTS / "rabbitmq-backlog.jsonl")
        sqs_export = sqs.export_to_jsonl(EXPORTS / "sqs-backlog.jsonl")
        kafka_export = kafka.export_to_jsonl(EXPORTS / "kafka-backlog.jsonl")
        for broker, rows in (("rabbitmq", rabbit_export), ("sqs", sqs_export), ("kafka", kafka_export)):
            recorder.event("export", broker, "export", result="ok", messages=len(rows))
        phase_marks.append({"phase": "export", "unresolved": total_messages, "rabbitmq_visible": rabbit.depth(), "sqs_visible": sqs.depth(), "kafka_retained": kafka.retained_records(), "kafka_actionable_lag": kafka.replay_lag()})

        rabbit_replay = matching(rabbit_export, "replay")
        sqs_replay = matching(sqs_export, "replay")
        canary_id = by_index(rabbit_replay, 0)["message_id"]
        batch_id = by_index(rabbit_replay, 1)["message_id"]

        rabbit_canary = rabbit.replay_records(rabbit_export, lambda record: record["message_id"] == canary_id)
        sqs_canary = sqs.send_records(sqs_export, sqs.main_url, lambda record: record["message_id"] == canary_id)
        kafka_canary = kafka.process_next(1, "replay")
        for broker, ids in (("rabbitmq", rabbit_canary), ("sqs", sqs_canary), ("kafka", kafka_canary)):
            for message_id in ids:
                recorder.event("canary_replay", broker, "replay", message_id, "transient_outage")
        phase_marks.append({"phase": "canary", "unresolved": total_messages - len(rabbit_canary), "rabbitmq_visible": rabbit.depth(), "sqs_visible": sqs.depth(), "kafka_retained": kafka.retained_records(), "kafka_actionable_lag": kafka.replay_lag()})

        rabbit_batch = rabbit.replay_records(rabbit_export, lambda record: record["message_id"] == batch_id)
        sqs_batch = sqs.send_records(sqs_export, sqs.main_url, lambda record: record["message_id"] == batch_id)
        kafka_batch = kafka.process_next(1, "replay")
        for broker, ids in (("rabbitmq", rabbit_batch), ("sqs", sqs_batch), ("kafka", kafka_batch)):
            for message_id in ids:
                recorder.event("batch_replay", broker, "replay", message_id, "schema_mismatch_fixed")
        phase_marks.append({"phase": "batch_replay", "unresolved": total_messages - len(rabbit_canary) - len(rabbit_batch), "rabbitmq_visible": rabbit.depth(), "sqs_visible": sqs.depth(), "kafka_retained": kafka.retained_records(), "kafka_actionable_lag": kafka.replay_lag()})

        discard_ids = [record["message_id"] for record in matching(rabbit_export, "discard")]
        hold_ids = [record["message_id"] for record in matching(rabbit_export, "hold")]
        kafka_discard = kafka.process_next(len(discard_ids), "discard")
        for message_id in discard_ids:
            recorder.event("documented_discard", "rabbitmq", "discard", message_id, next(record["category"] for record in rabbit_export if record["message_id"] == message_id))
            recorder.event("documented_discard", "sqs", "discard", message_id, next(record["category"] for record in sqs_export if record["message_id"] == message_id))
        for message_id in kafka_discard:
            recorder.event("documented_discard", "kafka", "discard", message_id, next(record["category"] for record in kafka_export if record["message_id"] == message_id))
        phase_marks.append({"phase": "discard", "unresolved": len(hold_ids), "rabbitmq_visible": rabbit.depth(), "sqs_visible": sqs.depth(), "kafka_retained": kafka.retained_records(), "kafka_actionable_lag": kafka.replay_lag()})

        rabbit_held = rabbit.restore_records(rabbit_export, predicate_for_disposition("hold"))
        sqs_held = sqs.send_records(sqs_export, sqs.dlq_url, predicate_for_disposition("hold"), rate_per_second=5)
        for message_id in rabbit_held:
            recorder.event("restore_hold", "rabbitmq", "hold", message_id, "duplicate_risk")
        for message_id in sqs_held:
            recorder.event("restore_hold", "sqs", "hold", message_id, "duplicate_risk")
        for message_id in hold_ids:
            recorder.event("restore_hold", "kafka", "hold", message_id, "duplicate_risk", note="offset intentionally left uncommitted")
        phase_marks.append({"phase": "close", "unresolved": len(hold_ids), "rabbitmq_visible": rabbit.depth(), "sqs_visible": sqs.depth(), "kafka_retained": kafka.retained_records(), "kafka_actionable_lag": kafka.replay_lag()})

        expected_replay_count = len(matching(rabbit_export, "replay"))
        expected_hold_count = len(hold_ids)
        verify = {
            "rabbitmq": {
                "source_depth": rabbit.depth(rabbit.main_queue),
                "dlq_depth": rabbit.depth(),
                "expected_source_depth": expected_replay_count,
                "expected_dlq_depth": expected_hold_count,
            },
            "sqs": {
                "source_depth": sqs.depth(sqs.main_url),
                "dlq_depth": sqs.depth(),
                "expected_source_depth": expected_replay_count,
                "expected_dlq_depth": expected_hold_count,
            },
            "kafka": {
                "source_records": kafka.retained_records(kafka.main_topic),
                "dlq_retained_records": kafka.retained_records(),
                "replay_lag": kafka.replay_lag(),
                "expected_source_records": expected_replay_count,
                "expected_replay_lag": expected_hold_count,
            },
        }
        failures = []
        if verify["rabbitmq"]["source_depth"] != expected_replay_count or verify["rabbitmq"]["dlq_depth"] != expected_hold_count:
            failures.append("rabbitmq final depths differ from expected")
        if verify["sqs"]["source_depth"] != expected_replay_count or verify["sqs"]["dlq_depth"] != expected_hold_count:
            failures.append("sqs final depths differ from expected")
        if verify["kafka"]["source_records"] != expected_replay_count or verify["kafka"]["replay_lag"] != expected_hold_count:
            failures.append("kafka final offsets/lag differ from expected")
        for broker, result in verify.items():
            recorder.event("verify", broker, "verify", result="ok" if not failures else "fail", **result)
        if failures:
            raise RuntimeError("; ".join(failures))

        summary = {
            "methodology": preserve_or_create_methodology(),
            "fixture": {
                "messagesPerBroker": len(fixtures),
                "dispositions": classifications,
                "categories": category_summary,
            },
            "execution": {
                "canaryReplayed": [canary_id],
                "batchReplayed": [batch_id],
                "discarded": discard_ids,
                "held": hold_ids,
                "verify": verify,
            },
            "phaseMarks": phase_marks,
        }
        (RESULTS / "run-summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True), encoding="utf-8")
        write_jsonl(RESULTS / "depth-samples.jsonl", phase_marks)
        render_triage_summary(category_summary, fixtures, RESULTS / "triage-summary.txt")
        render_filled_examples(summary)
        recorder.write()
        print((RESULTS / "triage-summary.txt").read_text(encoding="utf-8"))
        print("verification: pass")
    finally:
        rabbit.close()


if __name__ == "__main__":
    main()
