#!/usr/bin/env python3
"""Capture real cqlsh output for the Cassandra order-history schema artifact."""

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)
CONTAINER = "nosql-patterns-cassandra"

SEED_CQL = """
INSERT INTO nosql_modeling.order_status_events
  (order_id, day, event_ts, event_id, from_status, to_status, actor)
VALUES
  ('order-evidence-1000','2026-12-10','2026-12-10T12:00:00Z',11111111-1111-1111-8111-111111111111,'created','paid','checkout')
IF NOT EXISTS;
INSERT INTO nosql_modeling.order_status_events
  (order_id, day, event_ts, event_id, from_status, to_status, actor)
VALUES
  ('order-evidence-1000','2026-12-10','2026-12-10T12:03:11Z',22222222-2222-1222-8222-222222222222,'paid','packed','worker')
IF NOT EXISTS;
INSERT INTO nosql_modeling.order_status_events
  (order_id, day, event_ts, event_id, from_status, to_status, actor)
VALUES
  ('order-evidence-1000','2026-12-10','2026-12-10T13:05:00Z',33333333-3333-1333-8333-333333333333,'packed','shipped','carrier')
IF NOT EXISTS;
"""

DESCRIBE_CQL = "DESCRIBE TABLE nosql_modeling.order_status_events;"
VALID_QUERY = """
SELECT event_ts, from_status, to_status, actor
FROM nosql_modeling.order_status_events
WHERE order_id = 'order-evidence-1000'
  AND day = '2026-12-10'
  AND event_ts >= '2026-12-10T12:00:00Z';
"""
INVALID_QUERY = """
SELECT event_ts, from_status, to_status, actor
FROM nosql_modeling.order_status_events
WHERE order_id = 'order-evidence-1000'
  AND day >= '2026-12-09';
"""


def run(args, input_text=None):
    return subprocess.run(args, input=input_text, text=True, capture_output=True, check=False)


def run_cql(cql):
    return run(["docker", "exec", "-i", CONTAINER, "cqlsh"], input_text=cql)


def command_record(label, cql, result):
    return {
        "label": label,
        "cql": cql.strip(),
        "exitCode": result.returncode,
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def main():
    running = run(["docker", "ps", "--format", "{{.Names}}"])
    if CONTAINER not in running.stdout.splitlines():
        payload = {
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "skipped": True,
            "reason": f"Container {CONTAINER} is not running. Start it with: docker compose --profile schema-lab up -d cassandra",
        }
        out = RESULTS / "cassandra-query-validation.json"
        out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        print(f"skipped; wrote {out}")
        return

    schema_cql = (ROOT / "schemas" / "cassandra-order-events.cql").read_text(encoding="utf-8")
    commands = [
        command_record("schema", schema_cql, run_cql(schema_cql)),
        command_record("seed", SEED_CQL, run_cql(SEED_CQL)),
        command_record("describe", DESCRIBE_CQL, run_cql(DESCRIBE_CQL)),
        command_record("valid bounded query", VALID_QUERY, run_cql(VALID_QUERY)),
        command_record("rejected partition-key range", INVALID_QUERY, run_cql(INVALID_QUERY)),
    ]
    version = run_cql("SELECT release_version FROM system.local;")
    image = run(["docker", "inspect", "-f", "{{.Config.Image}}", CONTAINER]).stdout.strip()

    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "skipped": False,
        "environment": {
            "container": CONTAINER,
            "image": image,
            "releaseProbe": version.stdout.strip(),
        },
        "commands": commands,
    }
    out = RESULTS / "cassandra-query-validation.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = [f"capturedAt: {payload['generatedAt']}", f"image: {image}"]
    for command in commands:
        lines.extend(["", f"-- {command['label']}", command["cql"], command["stdout"].rstrip(), command["stderr"].rstrip()])
    transcript = RESULTS / "cassandra-query-validation.txt"
    transcript.write_text("\n".join(line for line in lines if line is not None), encoding="utf-8")
    print(f"wrote {out}")
    print(f"wrote {transcript}")


if __name__ == "__main__":
    main()
