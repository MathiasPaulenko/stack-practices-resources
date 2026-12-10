#!/usr/bin/env python3
"""Measure Redis memory usage for two checkout-reservation key designs."""

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import redis

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)

CART_COUNT = 1000


def cart_payload(index):
    return {
        "cartId": f"cart-{index:05d}",
        "customerId": f"customer-{index % 173}",
        "items": [
            {"sku": "SKU-100", "qty": 1, "unitPrice": 89.0},
            {"sku": "SKU-200", "qty": 2, "unitPrice": 19.0},
            {"sku": "SKU-300", "qty": 1, "unitPrice": 49.0},
        ],
        "reservationId": f"rsv-{index:05d}",
        "expiresAt": 1765400400,
    }


def measure_memory_usage(r, prefix, count):
    samples = [r.memory_usage(f"{prefix}:{i:05d}") for i in range(count)]
    return {
        "keys": count,
        "totalBytes": sum(samples),
        "meanBytesPerKey": round(sum(samples) / count, 2),
        "minBytesPerKey": min(samples),
        "maxBytesPerKey": max(samples),
    }


def main():
    r = redis.Redis(host="localhost", port=6379, db=15, decode_responses=True)
    r.ping()
    r.flushdb()

    for i in range(CART_COUNT):
        r.set(f"cart:string:{i:05d}", json.dumps(cart_payload(i), separators=(",", ":")), ex=900)

    pipe = r.pipeline()
    for i in range(CART_COUNT):
        key = f"cart:hash:{i:05d}"
        pipe.hset(
            key,
            mapping={
                "cartId": f"cart-{i:05d}",
                "customerId": f"customer-{i % 173}",
                "itemsJson": json.dumps(cart_payload(i)["items"], separators=(",", ":")),
                "reservationId": f"rsv-{i:05d}",
                "expiresAt": 1765400400,
            },
        )
        pipe.expire(key, 900)
    pipe.execute()

    info_after = r.info("memory")
    result = {
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "methodology": {
            "cartCount": CART_COUNT,
            "ttlSeconds": 900,
            "note": "MEMORY USAGE sampled from every key in db 15 after writing both models. Values include Redis object/key overhead and depend on version and allocator; use them to compare layouts inside this run, not as universal constants.",
        },
        "environment": {
            "redisImage": "redis:8.2",
            "client": "redis-py",
            "host": "local Docker container on Windows",
            "usedMemoryBytesAfterWrite": info_after.get("used_memory"),
        },
        "rows": [
            {"model": "json-string", **measure_memory_usage(r, "cart:string", CART_COUNT)},
            {"model": "hash-items-json", **measure_memory_usage(r, "cart:hash", CART_COUNT)},
        ],
    }
    out = RESULTS / "redis-memory.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
