#!/usr/bin/env python3
"""Seed and capture the deterministic Neo4j fraud-neighborhood evidence graph."""

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)
CONTAINER = "nosql-patterns-neo4j"
USER = "neo4j"
PASSWORD = "nosql-lab-password"

SEED_CYPHER = """
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer) REQUIRE c.id IS UNIQUE;
CREATE CONSTRAINT device_id_unique IF NOT EXISTS
FOR (d:Device) REQUIRE d.id IS UNIQUE;
CREATE CONSTRAINT address_id_unique IF NOT EXISTS
FOR (a:Address) REQUIRE a.id IS UNIQUE;
CREATE CONSTRAINT payment_instrument_id_unique IF NOT EXISTS
FOR (p:PaymentInstrument) REQUIRE p.id IS UNIQUE;

MERGE (order1000:Order {id: 'order-1000'})
  SET order1000.name = 'order-1000', order1000.total = 183.00, order1000.currency = 'USD'
MERGE (order1001:Order {id: 'order-1001'})
  SET order1001.name = 'order-1001', order1001.total = 92.00, order1001.currency = 'USD'
MERGE (order1002:Order {id: 'order-1002'})
  SET order1002.name = 'order-1002', order1002.total = 241.00, order1002.currency = 'USD'
MERGE (order1003:Order {id: 'order-1003'})
  SET order1003.name = 'order-1003', order1003.total = 74.00, order1003.currency = 'USD'

MERGE (customer42:Customer {id: 'customer-42'})
  SET customer42.name = 'customer-42', customer42.riskLabel = 'review'
MERGE (customer77:Customer {id: 'customer-77'})
  SET customer77.name = 'customer-77', customer77.riskLabel = 'watch'
MERGE (customer88:Customer {id: 'customer-88'})
  SET customer88.name = 'customer-88', customer88.riskLabel = 'clear'
MERGE (customer91:Customer {id: 'customer-91'})
  SET customer91.name = 'customer-91', customer91.riskLabel = 'review'

MERGE (device:Device {id: 'device-9f4'})
  SET device.name = 'device-9f4', device.kind = 'tablet', device.firstSeen = datetime('2026-11-18T09:30:00Z')
MERGE (address:Address {id: 'addr-118'})
  SET address.name = 'addr-118', address.city = 'Valencia', address.postcode = '46001'
MERGE (payment:PaymentInstrument {id: 'pm-4111'})
  SET payment.name = 'pm-4111', payment.kind = 'card', payment.last4 = '4111'

MERGE (order1000)-[:PLACED_BY]->(customer42)
MERGE (order1001)-[:PLACED_BY]->(customer77)
MERGE (order1002)-[:PLACED_BY]->(customer88)
MERGE (order1003)-[:PLACED_BY]->(customer91)

MERGE (customer42)-[:USED_DEVICE]->(device)
MERGE (customer77)-[:USED_DEVICE]->(device)
MERGE (customer42)-[:SHIPPED_TO]->(address)
MERGE (customer91)-[:SHIPPED_TO]->(address)
MERGE (customer77)-[:PAID_WITH]->(payment)
MERGE (customer88)-[:PAID_WITH]->(payment);
"""

PROBE_CYPHER = """
MATCH (o:Order {id: 'order-1000'})-[:PLACED_BY]->(c:Customer)
MATCH path = (c)-[:USED_DEVICE|SHIPPED_TO|PAID_WITH*1..3]-(shared)
RETURN shared.id AS sharedId, labels(shared) AS labels, length(path) AS distance
ORDER BY distance, sharedId
LIMIT 25;
"""

COUNT_CYPHER = """
MATCH (n)
RETURN labels(n)[0] AS label, count(*) AS count
ORDER BY label;
"""


def run_cypher(cypher):
    return subprocess.run(
        ["docker", "exec", "-i", CONTAINER, "cypher-shell", "-u", USER, "-p", PASSWORD, "--format", "plain"],
        input=cypher,
        text=True,
        capture_output=True,
        check=False,
    )


def main():
    seed = run_cypher(SEED_CYPHER)
    count = run_cypher(COUNT_CYPHER)
    probe = run_cypher(PROBE_CYPHER)
    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "container": CONTAINER,
            "image": "neo4j:5.26",
        },
        "seed": {
            "exitCode": seed.returncode,
            "stdout": seed.stdout,
            "stderr": seed.stderr,
        },
        "counts": {
            "cypher": COUNT_CYPHER.strip(),
            "exitCode": count.returncode,
            "stdout": count.stdout,
            "stderr": count.stderr,
        },
        "probe": {
            "cypher": PROBE_CYPHER.strip(),
            "exitCode": probe.returncode,
            "stdout": probe.stdout,
            "stderr": probe.stderr,
        },
    }
    out = RESULTS / "neo4j-fraud-graph-evidence.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    transcript = "\n".join([
        f"capturedAt: {payload['generatedAt']}",
        "image: neo4j:5.26",
        "",
        "-- counts",
        COUNT_CYPHER.strip(),
        count.stdout.rstrip(),
        count.stderr.rstrip(),
        "",
        "-- bounded neighborhood probe",
        PROBE_CYPHER.strip(),
        probe.stdout.rstrip(),
        probe.stderr.rstrip(),
    ])
    txt = RESULTS / "neo4j-fraud-graph-evidence.txt"
    txt.write_text(transcript, encoding="utf-8")
    print(f"wrote {out}")
    print(f"wrote {txt}")
    if seed.returncode or count.returncode or probe.returncode:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
