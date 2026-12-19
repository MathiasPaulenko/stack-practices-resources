import argparse
import json
import os
import statistics
import subprocess
import sys
import threading
import time
from datetime import date
from pathlib import Path

import psutil
from argon2 import PasswordHasher

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "outputs" / "argon2-concurrency.json"
PASSWORD = "supersecret-benchmark-input"


def worker_once(
    memory_cost: int,
    time_cost: int,
    parallelism: int,
    concurrency: int,
    sample_interval_s: float = 0.005,
    collect_trace: bool = False,
    tail_s: float = 0.0,
) -> dict:
    # Load the native code path without allocating the large measured memory payload.
    PasswordHasher(time_cost=1, memory_cost=1024, parallelism=1, hash_len=32, salt_len=16).hash(PASSWORD)
    process = psutil.Process(os.getpid())
    baseline = process.memory_info().rss
    peak = baseline
    stop = False
    memory_samples: list[tuple[int, int]] = []

    def hash_once() -> float:
        start = time.perf_counter_ns()
        PasswordHasher(
            time_cost=time_cost,
            memory_cost=memory_cost,
            parallelism=parallelism,
            hash_len=32,
            salt_len=16,
        ).hash(PASSWORD)
        return (time.perf_counter_ns() - start) / 1_000_000

    def sample_memory() -> None:
        nonlocal peak
        while not stop:
            now = time.perf_counter_ns()
            rss = process.memory_info().rss
            if collect_trace:
                memory_samples.append((now, rss))
            peak = max(peak, rss)
            time.sleep(sample_interval_s)

    sampler = threading.Thread(target=sample_memory)
    sampler.start()
    threads = []
    latencies: list[float] = []
    barrier = threading.Barrier(concurrency + 1)

    def target() -> None:
        barrier.wait()
        latencies.append(hash_once())

    for _ in range(concurrency):
        thread = threading.Thread(target=target)
        thread.start()
        threads.append(thread)
    start = time.perf_counter_ns()
    barrier.wait()
    for thread in threads:
        thread.join()
    wall_ms = (time.perf_counter_ns() - start) / 1_000_000
    if tail_s:
        time.sleep(tail_s)
    stop = True
    sampler.join()
    final_rss = process.memory_info().rss
    if collect_trace:
        memory_samples.append((time.perf_counter_ns(), final_rss))
    result = {
        "wallMs": round(wall_ms, 3),
        "perVerificationMedianMs": round(statistics.median(latencies), 3),
        "peakRssDeltaMiB": round((peak - baseline) / 1024 / 1024, 3),
    }
    if collect_trace:
        result["finalRssDeltaMiB"] = round((final_rss - baseline) / 1024 / 1024, 3)
        result["memoryTrace"] = [
            {
                "elapsedMs": round(max(0, (timestamp - start) / 1_000_000), 3),
                "rssDeltaMiB": round((rss - baseline) / 1024 / 1024, 3),
            }
            for timestamp, rss in memory_samples
        ]
    return result


def run_worker(args: argparse.Namespace) -> None:
    result = worker_once(
        args.memory,
        args.time_cost,
        args.parallelism,
        args.concurrency,
        sample_interval_s=args.sample_interval_ms / 1000,
        collect_trace=args.trace,
        tail_s=args.tail_ms / 1000,
    )
    print(json.dumps(result, sort_keys=True))


def measured_at() -> str:
    if OUTPUT.exists():
        try:
            existing = json.loads(OUTPUT.read_text(encoding="utf-8"))
            return existing["methodology"]["measuredAt"]
        except Exception:
            pass
    return date.today().isoformat()


def run_parent() -> None:
    profiles = [
        {"name": "owasp-minimum", "memoryCostKiB": 19456, "timeCost": 2, "parallelism": 1},
        {"name": "rfc-low-memory", "memoryCostKiB": 65536, "timeCost": 3, "parallelism": 4},
    ]
    rows = []
    for profile in profiles:
        for concurrency in (1, 2, 4, 8):
            samples = []
            for _ in range(3):
                result = subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).resolve()),
                        "--worker",
                        "--memory", str(profile["memoryCostKiB"]),
                        "--time-cost", str(profile["timeCost"]),
                        "--parallelism", str(profile["parallelism"]),
                        "--concurrency", str(concurrency),
                    ],
                    check=True,
                    capture_output=True,
                    text=True,
                )
                samples.append(json.loads(result.stdout.strip()))
            rows.append({
                "profile": profile["name"],
                "memoryCostKiB": profile["memoryCostKiB"],
                "timeCost": profile["timeCost"],
                "parallelism": profile["parallelism"],
                "concurrency": concurrency,
                "rawSamples": samples,
                "wallMsMedian": round(statistics.median(s["wallMs"] for s in samples), 3),
                "perVerificationMedianMs": round(statistics.median(s["perVerificationMedianMs"] for s in samples), 3),
                "peakRssDeltaMiBMedian": round(statistics.median(s["peakRssDeltaMiB"] for s in samples), 3),
                "theoreticalPayloadMiB": round(profile["memoryCostKiB"] * concurrency / 1024, 3),
            })
    document = {
        "methodology": {
            "measuredAt": measured_at(),
            "trialsPerCell": 3,
            "timing": "fresh Python process per trial; verifier threads released together after a small-memory warmup; process startup excluded from wallMs",
            "memory": "peak process RSS delta sampled every 5 ms; allocator noise included",
            "runtime": f"Python {sys.version.split()[0]}, argon2-cffi 25.1.0",
        },
        "results": rows,
    }
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {OUTPUT}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--worker", action="store_true")
    parser.add_argument("--memory", type=int)
    parser.add_argument("--time-cost", type=int)
    parser.add_argument("--parallelism", type=int)
    parser.add_argument("--concurrency", type=int)
    parser.add_argument("--trace", action="store_true")
    parser.add_argument("--tail-ms", type=float, default=0)
    parser.add_argument("--sample-interval-ms", type=float, default=5)
    args = parser.parse_args()
    if args.worker:
        run_worker(args)
    else:
        run_parent()


if __name__ == "__main__":
    main()
