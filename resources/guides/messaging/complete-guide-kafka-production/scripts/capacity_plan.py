#!/usr/bin/env python3
"""Worked Kafka capacity calculation used in the production guide."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

DEFAULTS = {
    "eventsPerSecond": 20_000,
    "averageEventBytes": 900,
    "compressedToRawRatio": 0.35,
    "replicationFactor": 3,
    "retentionSeconds": 7 * 24 * 60 * 60,
    "segmentAndIndexOverheadPct": 5,
    "operationalHeadroomPct": 30,
    "brokerCount": 6,
    "readFanOut": 3,
}


def gib(bytes_decimal):
    return bytes_decimal / (1024**3)


def calculate(inputs=DEFAULTS):
    raw_write_bytes_per_sec = inputs["eventsPerSecond"] * inputs["averageEventBytes"]
    compressed_write_bytes_per_sec = raw_write_bytes_per_sec * inputs["compressedToRawRatio"]
    retained_replicated_bytes = (
        compressed_write_bytes_per_sec * inputs["retentionSeconds"] * inputs["replicationFactor"]
    )
    with_overhead = retained_replicated_bytes * (1 + inputs["segmentAndIndexOverheadPct"] / 100)
    with_headroom = with_overhead * (1 + inputs["operationalHeadroomPct"] / 100)
    network_write_bytes_per_sec = compressed_write_bytes_per_sec * inputs["replicationFactor"]
    network_read_bytes_per_sec = compressed_write_bytes_per_sec * inputs["readFanOut"]
    return {
        "inputs": inputs,
        "rawWriteMiBPerSec": round(raw_write_bytes_per_sec / (1024**2), 2),
        "compressedWriteMiBPerSec": round(compressed_write_bytes_per_sec / (1024**2), 2),
        "retainedReplicatedGiB": round(gib(retained_replicated_bytes), 2),
        "retainedWithOverheadGiB": round(gib(with_overhead), 2),
        "retainedWithHeadroomGiB": round(gib(with_headroom), 2),
        "perBrokerGiB": round(gib(with_headroom) / inputs["brokerCount"], 2),
        "networkWriteMiBPerSec": round(network_write_bytes_per_sec / (1024**2), 2),
        "networkReadMiBPerSec": round(network_read_bytes_per_sec / (1024**2), 2),
        "totalNetworkMiBPerSec": round((network_write_bytes_per_sec + network_read_bytes_per_sec) / (1024**2), 2),
    }


def main():
    RESULTS.mkdir(parents=True, exist_ok=True)
    result = calculate()
    json_path = RESULTS / "capacity-worked-example.json"
    json_path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    csv_path = RESULTS / "capacity-worked-example.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["metric", "value"])
        for key, value in result.items():
            if key != "inputs":
                writer.writerow([key, value])
    measurements_path = RESULTS / "kafka-production-measurements.json"
    if measurements_path.exists():
        data = json.loads(measurements_path.read_text(encoding="utf-8"))
    else:
        data = {"methodology": {}, "experiments": {}}
    data.setdefault("experiments", {})["capacityWorkedExample"] = result
    measurements_path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
