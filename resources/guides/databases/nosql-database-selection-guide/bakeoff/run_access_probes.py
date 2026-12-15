#!/usr/bin/env python3
"""Run the same access-pattern probes against MongoDB, DynamoDB Local, and Cassandra.

This is a proof-of-fit harness, not a production benchmark. It uses one local node per
engine, Python clients, small data, and deterministic keys. Use it to verify that a
candidate can serve the required access paths and to expose write fan-out; do not use
its absolute latencies as managed-service performance promises.
"""

import argparse
import csv
import json
import math
import os
import random
import statistics
import string
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import boto3
import pymongo
import yaml
from boto3.dynamodb.conditions import Key
from cassandra.cluster import Cluster
from cassandra.concurrent import execute_concurrent_with_args
from cassandra.query import PreparedStatement
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

DEFAULTS = {
    "seed": 20261215,
    "tenants": 500,
    "events": 20_000,
    "probe_iterations": 300,
    "payload_bytes": 1200,
    "zipf_s": 1.1,
    "mongo_uri": os.environ.get("MONGO_URI", "mongodb://127.0.0.1:27018"),
    "dynamodb_endpoint": os.environ.get("DYNAMODB_ENDPOINT", "http://127.0.0.1:8001"),
    "cassandra_host": os.environ.get("CASSANDRA_HOST", "127.0.0.1"),
    "cassandra_port": int(os.environ.get("CASSANDRA_PORT", "9043")),
}

EVENT_TYPES = ["login", "purchase", "refund", "invite", "export", "settings"]
PROBE_NAMES = ["write_event", "read_tenant_configuration", "read_latest_tenant_events", "investigate_events_by_type"]


def percentile(values, pct):
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * pct / 100
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return ordered[int(rank)]
    return ordered[low] * (high - rank) + ordered[high] * (rank - low)


def summarize(latencies):
    return {
        "count": len(latencies),
        "mean_ms": round(statistics.fmean(latencies), 3),
        "p50_ms": round(percentile(latencies, 50), 3),
        "p95_ms": round(percentile(latencies, 95), 3),
        "p99_ms": round(percentile(latencies, 99), 3),
        "max_ms": round(max(latencies), 3),
    }


def make_payload(size, seed_text):
    alphabet = string.ascii_lowercase + string.digits
    base = (seed_text + ":" + alphabet) * ((size // (len(seed_text) + len(alphabet) + 1)) + 2)
    return base[:size]


def zipf_population(tenant_count, exponent):
    weights = [1 / ((rank + 1) ** exponent) for rank in range(tenant_count)]
    total = sum(weights)
    return [w / total for w in weights]


def build_fixture(config):
    rng = random.Random(config["seed"])
    tenants = [f"tenant-{idx:04d}" for idx in range(config["tenants"])]
    probabilities = zipf_population(config["tenants"], config["zipf_s"])
    chosen = rng.choices(tenants, probabilities, k=config["events"])
    counts = Counter(chosen)
    top_n = max(1, math.ceil(config["tenants"] * 0.01))
    top_share = sum(count for _, count in counts.most_common(top_n)) / config["events"]

    events = []
    per_tenant_seq = Counter()
    base_ms = 1_766_000_000_000
    for idx, tenant in enumerate(chosen):
        per_tenant_seq[tenant] += 1
        event_type = EVENT_TYPES[(idx + len(tenant)) % len(EVENT_TYPES)]
        event_id = f"evt-{idx:06d}"
        events.append({
            "tenant_id": tenant,
            "event_id": event_id,
            "ts": base_ms + idx * 37,
            "type": event_type,
            "status": "ok" if idx % 11 else "retry",
            "payload": make_payload(config["payload_bytes"], event_id),
        })

    tenant_docs = []
    for idx, tenant in enumerate(tenants):
        tenant_docs.append({
            "tenant_id": tenant,
            "plan": ["free", "pro", "enterprise"][idx % 3],
            "region": "us-east-1",
            "feature_flags": {"activity_stream": True, "exports": idx % 2 == 0},
        })

    return {
        "tenants": tenants,
        "tenant_docs": tenant_docs,
        "events": events,
        "counts": counts,
        "distribution": {
            "zipf_exponent": config["zipf_s"],
            "top_1_percent_tenant_share": round(top_share, 4),
            "hottest_tenant": counts.most_common(1)[0][0],
            "hottest_tenant_events": counts.most_common(1)[0][1],
        },
    }


def build_probe_plan(config, fixture):
    rng = random.Random(config["seed"] + 99)
    probabilities = zipf_population(config["tenants"], config["zipf_s"])
    tenants = fixture["tenants"]
    plan = []
    for idx in range(config["probe_iterations"]):
        tenant = rng.choices(tenants, probabilities, k=1)[0]
        event_type = EVENT_TYPES[(idx * 7 + 3) % len(EVENT_TYPES)]
        plan.append({"tenant_id": tenant, "type": event_type, "iteration": idx})
    return plan


def wait_for(pred, name, timeout=90):
    deadline = time.time() + timeout
    last_error = None
    while time.time() < deadline:
        try:
            if pred():
                return
        except Exception as exc:  # startup race only
            last_error = exc
        time.sleep(1)
    raise RuntimeError(f"{name} did not become ready: {last_error}")


def measure_call(func):
    start = time.perf_counter()
    result = func()
    elapsed = (time.perf_counter() - start) * 1000
    return elapsed, result


class MongoProbe:
    name = "mongodb"

    def __init__(self, config):
        self.client = MongoClient(config["mongo_uri"], serverSelectionTimeoutMS=3000)
        self.db = self.client["selection_probe"]
        wait_for(lambda: self.client.admin.command("ping").get("ok") == 1.0, "MongoDB", 30)

    def reset(self, fixture):
        self.client.drop_database("selection_probe")
        tenants = self.db["tenants"]
        events = self.db["tenant_events"]
        tenants.insert_many([dict(doc) for doc in fixture["tenant_docs"]])
        events.create_index([("tenant_id", pymongo.ASCENDING), ("ts", pymongo.DESCENDING)])
        events.create_index([("tenant_id", pymongo.ASCENDING), ("type", pymongo.ASCENDING), ("ts", pymongo.DESCENDING)])
        for start in range(0, len(fixture["events"]), 1000):
            events.insert_many([dict(event) for event in fixture["events"][start:start + 1000]], ordered=True)

    def write_event(self, event):
        self.db["tenant_events"].insert_one(event)
        return 1

    def read_tenant_configuration(self, tenant_id):
        return self.db["tenants"].find_one({"tenant_id": tenant_id})

    def read_latest_tenant_events(self, tenant_id):
        return list(self.db["tenant_events"].find({"tenant_id": tenant_id}).sort("ts", pymongo.DESCENDING).limit(20))

    def investigate_events_by_type(self, tenant_id, event_type):
        return list(self.db["tenant_events"].find({"tenant_id": tenant_id, "type": event_type}).sort("ts", pymongo.DESCENDING).limit(20))

    def close(self):
        self.client.close()

    def version(self):
        return self.client.server_info().get("version", "unknown")


class DynamoProbe:
    name = "dynamodb_local"

    def __init__(self, config):
        self.resource = boto3.resource(
            "dynamodb",
            endpoint_url=config["dynamodb_endpoint"],
            region_name="us-east-1",
            aws_access_key_id="local",
            aws_secret_access_key="local",
        )
        self.client = self.resource.meta.client
        wait_for(lambda: self.client.list_tables().get("TableNames") is not None, "DynamoDB Local", 30)

    def recreate_table(self, name, key_schema, attribute_definitions, gsis=None):
        existing = set(self.client.list_tables().get("TableNames", []))
        if name in existing:
            self.client.delete_table(TableName=name)
            self.resource.Table(name).wait_until_not_exists()
        args = {
            "TableName": name,
            "KeySchema": key_schema,
            "AttributeDefinitions": attribute_definitions,
            "BillingMode": "PAY_PER_REQUEST",
        }
        if gsis:
            args["GlobalSecondaryIndexes"] = gsis
        table = self.resource.create_table(**args)
        table.wait_until_exists()
        return table

    def reset(self, fixture):
        self.tenants = self.recreate_table(
            "selection_tenants",
            [{"AttributeName": "tenant_id", "KeyType": "HASH"}],
            [{"AttributeName": "tenant_id", "AttributeType": "S"}],
        )
        self.events = self.recreate_table(
            "selection_tenant_events",
            [
                {"AttributeName": "tenant_id", "KeyType": "HASH"},
                {"AttributeName": "ts_event_id", "KeyType": "RANGE"},
            ],
            [
                {"AttributeName": "tenant_id", "AttributeType": "S"},
                {"AttributeName": "ts_event_id", "AttributeType": "S"},
                {"AttributeName": "tenant_type", "AttributeType": "S"},
            ],
            gsis=[{
                "IndexName": "tenant_type_index",
                "KeySchema": [
                    {"AttributeName": "tenant_type", "KeyType": "HASH"},
                    {"AttributeName": "ts_event_id", "KeyType": "RANGE"},
                ],
                "Projection": {
                    "ProjectionType": "INCLUDE",
                    "NonKeyAttributes": ["type", "status", "ts"],
                },
            }],
        )
        with self.tenants.batch_writer() as batch:
            for doc in fixture["tenant_docs"]:
                batch.put_item(Item=doc)
        with self.events.batch_writer() as batch:
            for event in fixture["events"]:
                batch.put_item(Item=self.event_item(event))

    def event_item(self, event):
        return {
            "tenant_id": event["tenant_id"],
            "ts_event_id": f"{event['ts']:014d}#{event['event_id']}",
            "event_id": event["event_id"],
            "ts": event["ts"],
            "tenant_type": f"{event['tenant_id']}#{event['type']}",
            "type": event["type"],
            "status": event["status"],
            "payload": event["payload"],
        }

    def write_event(self, event):
        self.events.put_item(Item=self.event_item(event))
        return 1

    def read_tenant_configuration(self, tenant_id):
        return self.tenants.get_item(Key={"tenant_id": tenant_id}).get("Item")

    def read_latest_tenant_events(self, tenant_id):
        response = self.events.query(
            KeyConditionExpression=Key("tenant_id").eq(tenant_id),
            ScanIndexForward=False,
            Limit=20,
        )
        return response.get("Items", [])

    def investigate_events_by_type(self, tenant_id, event_type):
        response = self.events.query(
            IndexName="tenant_type_index",
            KeyConditionExpression=Key("tenant_type").eq(f"{tenant_id}#{event_type}"),
            ScanIndexForward=False,
            Limit=20,
        )
        return response.get("Items", [])

    def close(self):
        pass

    def version(self):
        return "amazon/dynamodb-local:3.1.0"


class CassandraProbe:
    name = "cassandra"

    def __init__(self, config):
        self.cluster = Cluster([config["cassandra_host"]], port=config["cassandra_port"], connect_timeout=5)
        self.session = None
        wait_for(self.try_connect, "Cassandra", 120)

    def try_connect(self):
        try:
            if self.session:
                self.session.shutdown()
            self.session = self.cluster.connect()
            return True
        except Exception:
            return False

    def reset(self, fixture):
        self.session.execute("DROP KEYSPACE IF EXISTS selection_probe")
        self.session.execute("CREATE KEYSPACE selection_probe WITH replication = {'class': 'SimpleStrategy', 'replication_factor': 1}")
        self.session.set_keyspace("selection_probe")
        self.session.execute("CREATE TABLE tenants (tenant_id text PRIMARY KEY, plan text, region text, feature_flags map<text, boolean>)")
        self.session.execute("""
            CREATE TABLE events_by_tenant (
              tenant_id text,
              ts bigint,
              event_id text,
              type text,
              status text,
              payload text,
              PRIMARY KEY ((tenant_id), ts, event_id)
            ) WITH CLUSTERING ORDER BY (ts DESC, event_id ASC)
        """)
        self.session.execute("""
            CREATE TABLE events_by_tenant_type (
              tenant_id text,
              type text,
              ts bigint,
              event_id text,
              status text,
              payload text,
              PRIMARY KEY ((tenant_id, type), ts, event_id)
            ) WITH CLUSTERING ORDER BY (ts DESC, event_id ASC)
        """)
        insert_tenant = self.session.prepare("INSERT INTO tenants (tenant_id, plan, region, feature_flags) VALUES (?, ?, ?, ?)")
        insert_event = self.session.prepare("INSERT INTO events_by_tenant (tenant_id, ts, event_id, type, status, payload) VALUES (?, ?, ?, ?, ?, ?)")
        insert_type = self.session.prepare("INSERT INTO events_by_tenant_type (tenant_id, type, ts, event_id, status, payload) VALUES (?, ?, ?, ?, ?, ?)")
        execute_concurrent_with_args(self.session, insert_tenant, [
            (doc["tenant_id"], doc["plan"], doc["region"], doc["feature_flags"]) for doc in fixture["tenant_docs"]
        ], concurrency=50)
        execute_concurrent_with_args(self.session, insert_event, [
            (event["tenant_id"], event["ts"], event["event_id"], event["type"], event["status"], event["payload"]) for event in fixture["events"]
        ], concurrency=50)
        execute_concurrent_with_args(self.session, insert_type, [
            (event["tenant_id"], event["type"], event["ts"], event["event_id"], event["status"], event["payload"]) for event in fixture["events"]
        ], concurrency=50)
        self.insert_event = self.session.prepare("INSERT INTO events_by_tenant (tenant_id, ts, event_id, type, status, payload) VALUES (?, ?, ?, ?, ?, ?)")
        self.insert_type = self.session.prepare("INSERT INTO events_by_tenant_type (tenant_id, type, ts, event_id, status, payload) VALUES (?, ?, ?, ?, ?, ?)")
        self.select_tenant = self.session.prepare("SELECT * FROM tenants WHERE tenant_id = ?")
        self.select_latest = self.session.prepare("SELECT * FROM events_by_tenant WHERE tenant_id = ? LIMIT 20")
        self.select_type = self.session.prepare("SELECT * FROM events_by_tenant_type WHERE tenant_id = ? AND type = ? LIMIT 20")

    def write_event(self, event):
        params = (event["tenant_id"], event["ts"], event["event_id"], event["type"], event["status"], event["payload"])
        type_params = (event["tenant_id"], event["type"], event["ts"], event["event_id"], event["status"], event["payload"])
        self.session.execute(self.insert_event, params)
        self.session.execute(self.insert_type, type_params)
        return 2

    def read_tenant_configuration(self, tenant_id):
        return self.session.execute(self.select_tenant, (tenant_id,)).one()

    def read_latest_tenant_events(self, tenant_id):
        return list(self.session.execute(self.select_latest, (tenant_id,)))

    def investigate_events_by_type(self, tenant_id, event_type):
        return list(self.session.execute(self.select_type, (tenant_id, event_type)))

    def close(self):
        self.cluster.shutdown()

    def version(self):
        row = self.session.execute("SELECT release_version FROM system.local").one()
        return row.release_version if row else "unknown"


def measured_event(config, fixture, iteration, tenant_id):
    event_id = f"probe-{config['seed']}-{iteration:04d}"
    return {
        "tenant_id": tenant_id,
        "event_id": event_id,
        "ts": 1_766_100_000_000 + iteration,
        "type": EVENT_TYPES[iteration % len(EVENT_TYPES)],
        "status": "ok",
        "payload": make_payload(config["payload_bytes"], event_id),
    }


def run_engine(engine, fixture, probe_plan, config):
    print(f"resetting and seeding {engine.name}")
    engine.reset(fixture)
    engine_name = engine.name
    result = {
        "status": "completed",
        "version": engine.version(),
        "probes": {},
        "notes": [],
    }
    raw_rows = []

    for name in PROBE_NAMES:
        latencies = []
        result_counts = []
        write_ops = []
        for item in probe_plan:
            if name == "write_event":
                event = measured_event(config, fixture, item["iteration"], item["tenant_id"])
                elapsed, operations = measure_call(lambda event=event: engine.write_event(event))
                write_ops.append(operations)
                result_counts.append(1)
            elif name == "read_tenant_configuration":
                elapsed, rows = measure_call(lambda item=item: engine.read_tenant_configuration(item["tenant_id"]))
                result_counts.append(1 if rows else 0)
            elif name == "read_latest_tenant_events":
                elapsed, rows = measure_call(lambda item=item: engine.read_latest_tenant_events(item["tenant_id"]))
                result_counts.append(len(rows))
            elif name == "investigate_events_by_type":
                elapsed, rows = measure_call(lambda item=item: engine.investigate_events_by_type(item["tenant_id"], item["type"]))
                result_counts.append(len(rows))
            else:
                raise ValueError(name)
            latencies.append(elapsed)
            raw_rows.append({
                "engine": engine_name,
                "probe": name,
                "iteration": item["iteration"],
                "tenant_id": item["tenant_id"],
                "latency_ms": round(elapsed, 4),
                "result_count": result_counts[-1],
            })
        summary = summarize(latencies)
        summary["mean_results_returned"] = round(statistics.fmean(result_counts), 2)
        if write_ops:
            summary["client_write_operations_per_logical_event"] = round(statistics.fmean(write_ops), 2)
        result["probes"][name] = summary
        print(f"  {name}: p50={summary['p50_ms']}ms p99={summary['p99_ms']}ms")
    return result, raw_rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--events", type=int, default=DEFAULTS["events"])
    parser.add_argument("--tenants", type=int, default=DEFAULTS["tenants"])
    parser.add_argument("--iterations", type=int, default=DEFAULTS["probe_iterations"])
    parser.add_argument("--engines", default="mongodb,dynamodb_local,cassandra")
    parser.add_argument("--output", default=str(RESULTS / "access-probes.json"))
    parser.add_argument("--raw-output", default=str(RESULTS / "probe-latencies.csv"))
    args = parser.parse_args()

    config = dict(DEFAULTS)
    config["events"] = args.events
    config["tenants"] = args.tenants
    config["probe_iterations"] = args.iterations

    fixture = build_fixture(config)
    probe_plan = build_probe_plan(config, fixture)
    selected = {name.strip() for name in args.engines.split(",")}

    constructors = {
        "mongodb": MongoProbe,
        "dynamodb_local": DynamoProbe,
        "cassandra": CassandraProbe,
    }

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "seed": config["seed"],
        "purpose": "proof-of-fit access probes; local containers; not a production benchmark",
        "configuration": {
            "tenants": config["tenants"],
            "seeded_events": config["events"],
            "probe_iterations_per_probe": config["probe_iterations"],
            "payload_bytes": config["payload_bytes"],
            "zipf_exponent": config["zipf_s"],
        },
        "distribution": fixture["distribution"],
        "engines": {},
        "fit_evidence": [
            {
                "probe": "investigate_events_by_type",
                "mongodb": "single event document plus tenant/type/time secondary index",
                "dynamodb_local": "GSI projects compact investigation metadata and still adds write/storage units in the managed service",
                "cassandra": "a second table is written explicitly, so each logical event costs two client-visible writes in this probe",
            },
            {
                "probe": "read_latest_tenant_events",
                "mongodb": "tenant/time index",
                "dynamodb_local": "partition key plus descending sort key",
                "cassandra": "partition key plus descending clustering order",
            },
        ],
        "caveats": [
            "DynamoDB Local verifies API shape and key design only. It does not reproduce AWS managed latency, throttling, partitions, replication, or failure behavior.",
            "MongoDB and Cassandra run as single local containers. Replication, shard routing, repair, compaction pressure, and multi-node failover are outside this run.",
            "Python client overhead differs by driver. Compare shapes and orders of magnitude, not small latency differences.",
        ],
    }
    all_raw = []

    unknown = selected - set(constructors)
    if unknown:
        raise ValueError(f"unknown engines: {sorted(unknown)}")

    for engine_name in [name for name in constructors if name in selected]:
        engine = constructors[engine_name](config)
        try:
            engine_result, raw_rows = run_engine(engine, fixture, probe_plan, config)
            report["engines"][engine_name] = engine_result
            all_raw.extend(raw_rows)
        finally:
            engine.close()

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    raw_output = Path(args.raw_output)
    with raw_output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["engine", "probe", "iteration", "tenant_id", "latency_ms", "result_count"])
        writer.writeheader()
        writer.writerows(all_raw)

    print(f"wrote {output}")
    print(f"wrote {raw_output}")


if __name__ == "__main__":
    main()
