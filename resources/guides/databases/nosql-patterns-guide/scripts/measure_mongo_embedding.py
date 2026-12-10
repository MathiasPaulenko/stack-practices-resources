#!/usr/bin/env python3
"""Measure MongoDB embedded-event growth against a referenced-event model."""

import copy
import json
import statistics
import time
from datetime import datetime, timezone
from pathlib import Path

from bson import BSON
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)

EVENT_COUNTS = [10, 100, 500, 1000, 2500]
REPEATS = 15


def event(order_id, sequence, include_order_id=False):
    doc = {
        "eventId": f"evt-{order_id}-{sequence:05d}",
        "type": "status.changed",
        "from": "created" if sequence % 4 else "paid",
        "to": ["paid", "packed", "shipped", "delivered"][sequence % 4],
        "actor": "fulfillment-worker-17",
        "at": datetime(2026, 12, 10, 12, 0, sequence % 60, tzinfo=timezone.utc),
    }
    if include_order_id:
        doc["orderId"] = order_id
    return doc


def timing_stats(samples):
    return {
        "medianMs": round(statistics.median(samples), 4),
        "p95Ms": round(sorted(samples)[int(len(samples) * 0.95) - 1], 4),
        "minMs": round(min(samples), 4),
        "maxMs": round(max(samples), 4),
    }


def timed(fn):
    samples = []
    for _ in range(REPEATS):
        start = time.perf_counter_ns()
        fn()
        samples.append((time.perf_counter_ns() - start) / 1_000_000)
    return timing_stats(samples)


def measure_count(db, count):
    embedded = db.embedded_orders
    referenced_orders = db.referenced_orders
    referenced_events = db.order_events

    order_id = f"order-{count}"
    events = [event(order_id, i) for i in range(count)]
    embedded_doc = {
        "_id": order_id,
        "customerId": "customer-42",
        "customerSnapshot": {"name": "Ada Lovelace", "tier": "gold"},
        "status": "shipped",
        "schemaVersion": 2,
        "items": [
            {"sku": "SKU-100", "name": "Mechanical keyboard", "qty": 1, "unitPrice": 89.0},
            {"sku": "SKU-200", "name": " wrist rest ".strip(), "qty": 1, "unitPrice": 19.0},
        ],
        "statusEvents": events,
        "eventCount": count,
    }
    embedded.insert_one(embedded_doc)
    bson_size = len(BSON.encode(embedded_doc))

    embedded_read = timed(lambda: embedded.find_one({"_id": order_id}))

    def timed_embedded_write():
        samples = []
        for sequence in range(REPEATS):
            embedded.replace_one({"_id": order_id}, copy.deepcopy(embedded_doc))
            start = time.perf_counter_ns()
            embedded.update_one(
                {"_id": order_id},
                {
                    "$push": {"statusEvents": event(order_id, count + 1 + sequence)},
                    "$inc": {"eventCount": 1},
                },
            )
            samples.append((time.perf_counter_ns() - start) / 1_000_000)
        return timing_stats(samples)

    embedded_update = timed_embedded_write()

    ref_order = dict(embedded_doc)
    ref_order.pop("statusEvents")
    referenced_orders.insert_one(ref_order)
    referenced_events.insert_many([event(order_id, i, include_order_id=True) for i in range(count)])

    def referenced_read():
        order = referenced_orders.find_one({"_id": order_id})
        list(referenced_events.find({"orderId": order_id}).sort("eventId", 1))
        return order

    referenced_read_timing = timed(referenced_read)

    def timed_referenced_write():
        samples = []
        for sequence in range(REPEATS):
            new_event = event(order_id, count + 1 + sequence, include_order_id=True)
            start = time.perf_counter_ns()
            referenced_events.insert_one(new_event)
            referenced_orders.update_one({"_id": order_id}, {"$inc": {"eventCount": 1}})
            samples.append((time.perf_counter_ns() - start) / 1_000_000)
            referenced_events.delete_one({"orderId": order_id, "eventId": new_event["eventId"]})
            referenced_orders.update_one({"_id": order_id}, {"$inc": {"eventCount": -1}})
        return timing_stats(samples)

    referenced_update = timed_referenced_write()

    embedded.delete_many({"_id": order_id})
    referenced_orders.delete_many({"_id": order_id})
    referenced_events.delete_many({"orderId": order_id})

    return {
        "eventsEmbedded": count,
        "embeddedDocumentBytes": bson_size,
        "embeddedUpdate": embedded_update,
        "embeddedRead": embedded_read,
        "referencedUpdate": referenced_update,
        "referencedRead": referenced_read_timing,
    }


def main():
    client = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    db = client["nosql_modeling_lab"]
    for name in ["embedded_orders", "referenced_orders", "order_events"]:
        db[name].drop()
    db.order_events.create_index([("orderId", 1), ("eventId", 1)])

    rows = [measure_count(db, count) for count in EVENT_COUNTS]
    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "methodology": {
            "repeats": REPEATS,
            "eventCounts": EVENT_COUNTS,
            "note": "Median and p95 client-measured milliseconds on one local MongoDB container. Referenced writes intentionally perform two writes: insert event plus increment the order counter. Each repetition starts from the same event count; state reset happens outside the timed region. This is a design experiment, not a vendor benchmark.",
        },
        "environment": {
            "mongoImage": "mongo:8.0",
            "client": "pymongo",
            "host": "local Docker container on Windows",
        },
        "rows": rows,
    }
    out = RESULTS / "mongodb-embedding.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
