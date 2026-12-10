#!/usr/bin/env python3
"""Measure MongoDB read cost for full history and bounded recent-history shapes."""

import json
from datetime import datetime, timezone
from pathlib import Path

from bson import BSON
from measure_mongo_embedding import EVENT_COUNTS, REPEATS, event, timed
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)
RECENT_LIMIT = 20


def base_order(order_id, events):
    return {
        "_id": order_id,
        "customerId": "customer-42",
        "customerSnapshot": {"name": "Ada Lovelace", "tier": "gold"},
        "status": "shipped",
        "schemaVersion": 2,
        "items": [
            {"sku": "SKU-100", "name": "Mechanical keyboard", "qty": 1, "unitPrice": 89.0},
            {"sku": "SKU-200", "name": "wrist rest", "qty": 1, "unitPrice": 19.0},
        ],
        "statusEvents": events,
        "eventCount": len(events),
    }


def measure_count(db, count):
    embedded = db.read_shape_embedded_orders
    referenced_orders = db.read_shape_referenced_orders
    referenced_events = db.read_shape_order_events

    order_id = f"read-shape-{count}"
    events = [event(order_id, i) for i in range(count)]
    embedded_doc = base_order(order_id, events)
    embedded.insert_one(embedded_doc)

    ref_order = dict(embedded_doc)
    ref_order.pop("statusEvents")
    referenced_orders.insert_one(ref_order)
    referenced_events.insert_many([event(order_id, i, include_order_id=True) for i in range(count)])

    embedded_full = timed(lambda: embedded.find_one({"_id": order_id}))
    embedded_recent = timed(
        lambda: embedded.find_one(
            {"_id": order_id},
            {"statusEvents": {"$slice": -RECENT_LIMIT}},
        )
    )

    def read_referenced_full():
        referenced_orders.find_one({"_id": order_id})
        return list(referenced_events.find({"orderId": order_id}).sort("eventId", 1))

    def read_referenced_recent():
        referenced_orders.find_one({"_id": order_id})
        return list(referenced_events.find({"orderId": order_id}).sort("eventId", -1).limit(RECENT_LIMIT))

    referenced_full = timed(read_referenced_full)
    referenced_recent = timed(read_referenced_recent)

    embedded.delete_many({"_id": order_id})
    referenced_orders.delete_many({"_id": order_id})
    referenced_events.delete_many({"orderId": order_id})

    return {
        "eventsEmbedded": count,
        "embeddedDocumentBytes": len(BSON.encode(embedded_doc)),
        "embeddedFullRead": embedded_full,
        "embeddedRecentRead": embedded_recent,
        "referencedFullRead": referenced_full,
        "referencedRecentRead": referenced_recent,
    }


def main():
    client = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=5000)
    client.admin.command("ping")
    db = client["nosql_modeling_lab"]
    for name in ["read_shape_embedded_orders", "read_shape_referenced_orders", "read_shape_order_events"]:
        db[name].drop()
    db.read_shape_order_events.create_index([("orderId", 1), ("eventId", -1)])

    rows = [measure_count(db, count) for count in EVENT_COUNTS]
    payload = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "methodology": {
            "repeats": REPEATS,
            "eventCounts": EVENT_COUNTS,
            "recentLimit": RECENT_LIMIT,
            "note": "Median and p95 client-measured milliseconds on one local MongoDB container. Embedded recent reads use a $slice projection; referenced reads fetch the order plus the event slice. This is a read-shape experiment, not a vendor benchmark.",
        },
        "environment": {
            "mongoImage": "mongo:8.0",
            "client": "pymongo",
            "host": "local Docker container on Windows",
        },
        "rows": rows,
    }
    out = RESULTS / "mongodb-read-shapes.json"
    out.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
