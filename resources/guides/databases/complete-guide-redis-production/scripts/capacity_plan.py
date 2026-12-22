#!/usr/bin/env python3
"""Worked capacity calculation derived from the measured serialization dataset."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
DATA_PATH = RESULTS / "redis-production-measurements.json"
OBJECTS = 5_000_000
SHAPE = "medium"
FRAGMENTATION_ALLOWANCE = 0.15
REPLICATION_BACKLOG_BYTES = 64 * 1024 * 1024


def gib(value):
    return round(value / (1024 ** 3), 2)


def main():
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    rows = [
        row for row in data["experiments"]["memorySerialization"]
        if row["shape"] == SHAPE
    ]
    output = []
    for row in sorted(rows, key=lambda item: item["encoding"]):
        data_bytes = int(OBJECTS * row["bytesPerObject"])
        fragmentation_bytes = int(data_bytes * FRAGMENTATION_ALLOWANCE)
        copy_on_write_headroom = data_bytes
        total = data_bytes + fragmentation_bytes + REPLICATION_BACKLOG_BYTES + copy_on_write_headroom
        output.append({
            "scenario": f"{OBJECTS:,} {SHAPE} objects as {row['encoding']}",
            "objects": OBJECTS,
            "encoding": row["encoding"],
            "measuredBytesPerObject": row["bytesPerObject"],
            "dataGiB": gib(data_bytes),
            "fragmentationAllowanceGiB": gib(fragmentation_bytes),
            "replicationBacklogGiB": gib(REPLICATION_BACKLOG_BYTES),
            "copyOnWriteHeadroomGiB": gib(copy_on_write_headroom),
            "plannedMemoryGiB": gib(total),
        })
    (RESULTS / "capacity-worked-example.json").write_text(
        json.dumps({
            "assumptions": {
                "shape": SHAPE,
                "objects": OBJECTS,
                "fragmentationAllowance": FRAGMENTATION_ALLOWANCE,
                "replicationBacklogBytes": REPLICATION_BACKLOG_BYTES,
                "copyOnWriteHeadroom": "100% of dataset bytes; worst-case conservative headroom, not a prediction",
            },
            "rows": output,
        }, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    with (RESULTS / "capacity-worked-example.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(output[0].keys()))
        writer.writeheader()
        writer.writerows(output)
    print("wrote capacity worked example")


if __name__ == "__main__":
    main()
