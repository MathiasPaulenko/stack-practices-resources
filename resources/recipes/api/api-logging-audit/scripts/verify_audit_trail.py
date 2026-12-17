from __future__ import annotations

import argparse
import csv
import hashlib
import json
from io import StringIO
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"
SCHEMA_PATH = ROOT / "schema" / "audit-event.schema.json"
STACKS = ("python", "node", "java")
SCENARIOS = ("refund_success", "refund_failure", "refund_denied", "export_success")
EXPECTED = {
    "refund_success": ("orders.refund", "success"),
    "refund_failure": ("orders.refund", "failure"),
    "refund_denied": ("orders.refund", "denied"),
    "export_success": ("orders.export", "success"),
}
EXPECTED_CORRELATION_IDS = {
    "refund_success": "corr-refund-success-001",
    "refund_failure": "corr-refund-failure-001",
    "refund_denied": "corr-refund-denied-001",
    "export_success": "corr-export-success-001",
}
EXPECTED_CLIENT_IP = "198.51.100.23"
SECRET_VALUES = (
    "correct horse battery staple",
    "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJkZW1vIn0.signature",
    "Bearer demo-user-42",
)


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def fixture_path(stack: str) -> Path:
    return FIXTURES / f"audit-events.{stack}.jsonl"


def load_entries(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def chain_error(entries: list[dict[str, Any]]) -> dict[str, Any] | None:
    previous_hash = "0" * 64
    for expected_sequence, entry in enumerate(entries, start=1):
        if entry.get("sequence") != expected_sequence:
            return {
                "kind": "sequence",
                "sequence": entry.get("sequence"),
                "expected_sequence": expected_sequence,
            }
        if entry.get("previous_hash") != previous_hash:
            return {
                "kind": "previous_hash",
                "sequence": entry.get("sequence"),
                "expected_previous_hash": previous_hash,
                "recorded_previous_hash": entry.get("previous_hash"),
            }
        chain_part = {
            "sequence": entry["sequence"],
            "previous_hash": entry["previous_hash"],
            "event": entry["event"],
        }
        recomputed = sha256_hex(canonical_json(chain_part))
        if recomputed != entry.get("entry_hash"):
            return {
                "kind": "entry_hash",
                "sequence": entry.get("sequence"),
                "event_id": entry.get("event", {}).get("event_id"),
                "recomputed_entry_hash": recomputed,
                "recorded_entry_hash": entry.get("entry_hash"),
            }
        previous_hash = entry["entry_hash"]
    return None


def load_responses() -> dict[str, Any]:
    path = FIXTURES / "harness-responses.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def verify_fixtures() -> dict[str, Any]:
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    responses = load_responses()
    fixtures: dict[str, list[dict[str, Any]]] = {}
    checks: list[dict[str, Any]] = []

    def check(name: str, passed: bool, detail: str) -> None:
        checks.append({"name": name, "status": "PASS" if passed else "FAIL", "detail": detail})

    missing = [stack for stack in STACKS if not fixture_path(stack).exists()]
    if missing:
        check("fixtures present", False, "missing: " + ", ".join(missing))
        return finalize(checks, {}, {})
    check("fixtures present", True, "python, node and java JSONL fixtures exist")

    for stack in STACKS:
        fixtures[stack] = load_entries(fixture_path(stack))

    counts = {stack: len(entries) for stack, entries in fixtures.items()}
    check("scenario count", all(count == len(SCENARIOS) for count in counts.values()), str(counts))

    schema_errors = []
    for stack, entries in fixtures.items():
        for index, entry in enumerate(entries):
            scenario = SCENARIOS[index] if index < len(SCENARIOS) else f"extra_{index}"
            errors = sorted(validator.iter_errors(entry["event"]), key=lambda error: list(error.path))
            for error in errors:
                schema_errors.append(f"{stack}/{scenario}: {error.message}")
    check("schema validation", not schema_errors, "; ".join(schema_errors) or "12/12 events conform to audit-event/1")

    raw_by_stack = {stack: fixture_path(stack).read_bytes() for stack in STACKS}
    check(
        "cross-stack bytes",
        raw_by_stack["python"] == raw_by_stack["node"] == raw_by_stack["java"],
        "fixtures are byte-identical" if len(set(raw_by_stack.values())) == 1 else "fixture bytes differ",
    )

    canonical_errors = []
    for stack in STACKS:
        raw_text = raw_by_stack[stack].decode("utf-8")
        lines = raw_text.splitlines()
        if not raw_text.endswith("\n"):
            canonical_errors.append(f"{stack}: missing final newline")
        for index, line in enumerate(lines):
            scenario = SCENARIOS[index] if index < len(SCENARIOS) else f"extra_{index}"
            parsed = json.loads(line)
            if line != canonical_json(parsed):
                canonical_errors.append(f"{stack}/{scenario}: stored line is not canonical JSON")
    check(
        "canonical storage encoding",
        not canonical_errors,
        "; ".join(canonical_errors) or "12/12 stored lines use canonical JSON encoding",
    )

    client_ip_errors = []
    for stack, entries in fixtures.items():
        for index, scenario in enumerate(SCENARIOS):
            if index >= len(entries):
                continue
            if entries[index]["event"].get("client_ip") != EXPECTED_CLIENT_IP:
                client_ip_errors.append(f"{stack}/{scenario}")
    check(
        "proxy client IP propagation",
        not client_ip_errors,
        "; ".join(client_ip_errors) or "12/12 events preserve the documented test client IP",
    )

    secrets_found = []
    redacted_count = 0
    for stack, raw in raw_by_stack.items():
        text = raw.decode("utf-8")
        redacted_count += text.count("[REDACTED]")
        for secret in SECRET_VALUES:
            if secret in text:
                secrets_found.append(f"{stack}: {secret}")
    check("redaction", not secrets_found and redacted_count >= 6, "; ".join(secrets_found) or f"{redacted_count} redacted values, no fixture contains the submitted secrets")

    outcome_errors = []
    for stack, entries in fixtures.items():
        for index, scenario in enumerate(SCENARIOS):
            if index >= len(entries):
                continue
            event = entries[index]["event"]
            expected_action, expected_outcome = EXPECTED[scenario]
            if event["action"] != expected_action or event["outcome"] != expected_outcome:
                outcome_errors.append(f"{stack}/{scenario}: {event['action']}/{event['outcome']}")
    check("action and outcome matrix", not outcome_errors, "; ".join(outcome_errors) or "success, failure, denied and sensitive export events match the scenario matrix")

    injection_errors = []
    for stack, entries in fixtures.items():
        for index, entry in enumerate(entries[:2]):
            note = entry["event"].get("metadata", {}).get("client_metadata", {}).get("note", "")
            if "\n" not in note:
                injection_errors.append(f"{stack}/{SCENARIOS[index]}")
    check(
        "log-injection encoding",
        not injection_errors,
        "; ".join(injection_errors) or "embedded newlines round-trip as JSON escapes inside single JSONL lines",
    )

    correlation_errors = []
    for stack, entries in fixtures.items():
        for index, scenario in enumerate(SCENARIOS):
            if index >= len(entries):
                continue
            expected_correlation = EXPECTED_CORRELATION_IDS[scenario]
            response_correlation = responses.get(stack, {}).get(scenario, {}).get("correlation_id")
            event_correlation = entries[index]["event"]["correlation_id"]
            if event_correlation != expected_correlation:
                correlation_errors.append(f"{stack}/{scenario}: event has {event_correlation}, not the submitted ID")
            if response_correlation != expected_correlation:
                correlation_errors.append(f"{stack}/{scenario}: response header does not echo the submitted ID")
    detail = "12/12 response headers and audit events preserve the submitted correlation IDs" if responses else "harness response file absent; event correlation not compared with headers"
    check("correlation propagation", not correlation_errors and bool(responses), "; ".join(correlation_errors) or detail)

    chain_errors = {stack: chain_error(entries) for stack, entries in fixtures.items()}
    chain_failures = {stack: error for stack, error in chain_errors.items() if error}
    check(
        "hash chain",
        not chain_failures,
        json.dumps(chain_failures, sort_keys=True) if chain_failures else "12/12 entries recompute and link correctly",
    )

    volume_rows: list[dict[str, Any]] = []
    for stack, entries in fixtures.items():
        lines = fixture_path(stack).read_text(encoding="utf-8").splitlines()
        for index, entry in enumerate(entries):
            if index >= len(SCENARIOS):
                continue
            volume_rows.append(
                {
                    "stack": stack,
                    "scenario": SCENARIOS[index],
                    "event_bytes": len(canonical_json(entry["event"]).encode("utf-8")),
                    "stored_entry_bytes": len((lines[index] + "\n").encode("utf-8")),
                }
            )

    event_sizes = [row["event_bytes"] for row in volume_rows]
    entry_sizes = [row["stored_entry_bytes"] for row in volume_rows]
    metrics = {
        "event_bytes_min": min(event_sizes),
        "event_bytes_max": max(event_sizes),
        "stored_entry_bytes_min": min(entry_sizes),
        "stored_entry_bytes_max": max(entry_sizes),
    }
    write_volume_csv(volume_rows)
    write_tamper_report(fixtures["python"])
    result = finalize(checks, volume_rows, metrics)
    write_reports(result)
    return result


def finalize(checks: list[dict[str, Any]], volume_rows: list[dict[str, Any]], metrics: dict[str, Any]) -> dict[str, Any]:
    return {
        "checks": checks,
        "passed": sum(1 for check in checks if check["status"] == "PASS"),
        "failed": sum(1 for check in checks if check["status"] == "FAIL"),
        "metrics": metrics,
        "volume_rows": volume_rows,
    }


def write_volume_csv(rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    output = StringIO()
    writer = csv.DictWriter(output, fieldnames=("stack", "scenario", "event_bytes", "stored_entry_bytes"), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    (FIXTURES / "volume-bytes.csv").write_text(output.getvalue(), encoding="utf-8", newline="")


def write_tamper_report(entries: list[dict[str, Any]]) -> None:
    if not entries:
        return
    tampered = json.loads(canonical_json(entries[0]))
    tampered["event"]["metadata"]["amount_cents"] = tampered["event"]["metadata"]["amount_cents"] + 1
    error = chain_error([tampered])
    lines = [
        "tamper-evidence verification",
        "mutation: event.metadata.amount_cents in sequence 1 was increased by 1 cent after writing",
    ]
    if error:
        lines.extend(
            [
                f"result: DETECTED at sequence {error['sequence']}",
                f"event_id: {error['event_id']}",
                f"recorded_entry_hash: {error['recorded_entry_hash']}",
                f"recomputed_entry_hash: {error['recomputed_entry_hash']}",
            ]
        )
    else:
        lines.append("result: NOT DETECTED")
    (FIXTURES / "tamper-report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def write_reports(result: dict[str, Any]) -> None:
    report_json = {
        "checks": result["checks"],
        "passed": result["passed"],
        "failed": result["failed"],
        "metrics": result["metrics"],
    }
    (FIXTURES / "verification-report.json").write_text(
        json.dumps(report_json, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    lines = ["audit-trail verification report"]
    lines.extend(f"{check['status']} {check['name']}: {check['detail']}" for check in result["checks"])
    if result["metrics"]:
        metrics = result["metrics"]
        lines.append(
            "size: events "
            f"{metrics['event_bytes_min']}-{metrics['event_bytes_max']} bytes; "
            f"stored entries {metrics['stored_entry_bytes_min']}-{metrics['stored_entry_bytes_max']} bytes"
        )
    lines.append(f"summary: {result['passed']} passed, {result['failed']} failed")
    (FIXTURES / "verification-report.txt").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    global FIXTURES
    parser = argparse.ArgumentParser(description="Verify audit-event fixtures across Python, Node and Java")
    parser.add_argument("--fixtures", type=Path, default=FIXTURES, help="directory containing the three JSONL fixtures and harness-responses.json")
    args = parser.parse_args()
    FIXTURES = args.fixtures.resolve()
    result = verify_fixtures()
    print((FIXTURES / "verification-report.txt").read_text(encoding="utf-8"))
    return 0 if result["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
