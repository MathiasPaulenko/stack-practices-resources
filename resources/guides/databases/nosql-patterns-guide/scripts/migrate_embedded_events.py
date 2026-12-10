#!/usr/bin/env python3
"""Copy embedded statusEvents into order_events and remove the array atomically enough for a controlled migration.

This script is intentionally small so it can be read as a migration pattern. In a real
deployment you would run it in batches, keep the writer dual-writing during the cutover,
and verify counts before enabling reads from the referenced model.
"""

import argparse

from pymongo import MongoClient


def migrate_order(db, order_id, batch_size=500):
    embedded = db.embedded_orders
    events = db.order_events
    doc = embedded.find_one({"_id": order_id}, {"statusEvents": 1})
    if not doc:
        raise SystemExit(f"order not found: {order_id}")

    rows = doc.get("statusEvents", [])
    copied = 0
    for offset in range(0, len(rows), batch_size):
        batch = []
        for row in rows[offset : offset + batch_size]:
            row = dict(row)
            row["orderId"] = order_id
            batch.append(row)
        if batch:
            events.insert_many(batch, ordered=False)
            copied += len(batch)

    embedded.update_one(
        {"_id": order_id},
        {"$unset": {"statusEvents": ""}, "$set": {"eventsMigrated": True, "eventCount": copied}},
    )
    return copied


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("order_id")
    parser.add_argument("--uri", default="mongodb://localhost:27017")
    parser.add_argument("--database", default="nosql_modeling_lab")
    args = parser.parse_args()

    db = MongoClient(args.uri)[args.database]
    copied = migrate_order(db, args.order_id)
    print(f"migrated {copied} embedded events for {args.order_id}")


if __name__ == "__main__":
    main()
