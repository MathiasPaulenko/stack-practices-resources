import copy
import json
import os
import platform
import statistics
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BUILD = ROOT / "build"
TARGETS = (("small", 1024), ("medium", 8192), ("large", 65536))
MIN_SAMPLE_NS = 30_000_000
REPETITIONS = 7
MAX_ITERATIONS = 1_000_000


def make_payload(item_count):
    return {
        "schema": "memoization-copy-benchmark/v1",
        "items": [
            {
                "id": index,
                "tenant": f"tenant-{index % 8}",
                "sku": f"sku-{index:04d}",
                "active": index % 2 == 0,
                "priceCents": 1000 + index,
                "attributes": {
                    "color": "blue",
                    "size": "large",
                    "weightGrams": 100 + index,
                },
                "tags": ["cache", "memoization", "benchmark", f"tag-{index % 16}"],
            }
            for index in range(item_count)
        ],
    }


def encoded_size(payload):
    return len(json.dumps(payload, separators=(",", ":")).encode("utf-8"))


def payload_for_target(target_bytes):
    low = 1
    high = 4096
    while low < high:
        middle = (low + high) // 2
        if encoded_size(make_payload(middle)) < target_bytes:
            low = middle + 1
        else:
            high = middle
    return make_payload(low)


def measure(payload, copy_mode):
    def operation():
        value = copy.deepcopy(payload) if copy_mode else payload
        return len(value["items"]) + len(value["schema"])

    iterations = 1
    while True:
        started = time.perf_counter_ns()
        checksum = 0
        for _ in range(iterations):
            checksum += operation()
        elapsed = time.perf_counter_ns() - started
        if checksum < 0:
            raise AssertionError("unreachable checksum guard")
        if elapsed >= MIN_SAMPLE_NS or iterations >= MAX_ITERATIONS:
            break
        iterations *= 2

    def fixed_sample():
        started = time.perf_counter_ns()
        checksum = 0
        for _ in range(iterations):
            checksum += operation()
        elapsed = time.perf_counter_ns() - started
        if checksum < 0:
            raise AssertionError("unreachable checksum guard")
        return elapsed / iterations

    fixed_sample()
    samples = [fixed_sample() for _ in range(REPETITIONS)]
    return {
        "medianNsPerHit": statistics.median(samples),
        "minNsPerHit": min(samples),
        "maxNsPerHit": max(samples),
        "iterations": iterations,
        "samplesNsPerHit": samples,
    }


def main():
    measurements = []
    for size_class, target_bytes in TARGETS:
        payload = payload_for_target(target_bytes)
        reference = measure(payload, copy_mode=False)
        defensive_copy = measure(payload, copy_mode=True)
        measurement = {
            "runtime": "python",
            "sizeClass": size_class,
            "targetBytes": target_bytes,
            "encodedBytes": encoded_size(payload),
            "items": len(payload["items"]),
            "reference": reference,
            "copy": defensive_copy,
            "copyOverheadRatio": defensive_copy["medianNsPerHit"] / reference["medianNsPerHit"],
        }
        measurements.append(measurement)
        print(
            f"python {size_class}: encodedBytes={measurement['encodedBytes']} "
            f"referenceMedianNs={reference['medianNsPerHit']:.0f} "
            f"copyMedianNs={defensive_copy['medianNsPerHit']:.0f}"
        )

    data = {
        "environment": {
            "runtime": platform.python_version(),
            "implementation": platform.python_implementation(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "processor": platform.processor() or platform.machine(),
            "cpuCount": os.cpu_count() or 1,
        },
        "measurements": measurements,
    }
    BUILD.mkdir(exist_ok=True)
    (BUILD / "python-copy-cost.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
