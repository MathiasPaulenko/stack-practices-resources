import argparse
import hashlib
import json
import statistics
import time
from pathlib import Path

import bcrypt
from argon2 import PasswordHasher

PASSWORD = "supersecret-benchmark-input"
PROFILES = {
    "bcrypt": {
        "cost10": {"cost": 10},
        "cost12": {"cost": 12},
        "cost14": {"cost": 14},
    },
    "argon2id": {
        "owasp-minimum": {"memory_cost": 19456, "time_cost": 2, "parallelism": 1},
        "rfc-low-memory": {"memory_cost": 65536, "time_cost": 3, "parallelism": 4},
        "single-lane-64mib": {"memory_cost": 65536, "time_cost": 3, "parallelism": 1},
    },
    "pbkdf2": {
        "210k": {"iterations": 210_000},
        "owasp-fips": {"iterations": 600_000},
        "1m": {"iterations": 1_000_000},
    },
}


def bench_once(algorithm: str, profile: dict) -> float:
    start = time.perf_counter_ns()
    if algorithm == "bcrypt":
        bcrypt.hashpw(
            PASSWORD.encode("utf-8"), bcrypt.gensalt(rounds=profile["cost"])
        )
    elif algorithm == "argon2id":
        PasswordHasher(**profile).hash(PASSWORD)
    elif algorithm == "pbkdf2":
        hashlib.pbkdf2_hmac(
            "sha256",
            PASSWORD.encode("utf-8"),
            b"benchmark-fixed-salt",
            profile["iterations"],
            dklen=32,
        )
    else:
        raise ValueError(f"unknown algorithm: {algorithm}")
    return (time.perf_counter_ns() - start) / 1_000_000


def percentile(values: list[float], fraction: float) -> float:
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, round((len(ordered) - 1) * fraction)))
    return ordered[index]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--algorithm", choices=sorted(PROFILES), required=True)
    parser.add_argument("--profile", required=True)
    parser.add_argument("--runs", type=int, default=5)
    parser.add_argument("--warmup", type=int, default=1)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    try:
        profile = PROFILES[args.algorithm][args.profile]
    except KeyError as exc:
        raise SystemExit(f"unknown profile {args.profile} for {args.algorithm}") from exc

    for _ in range(args.warmup):
        bench_once(args.algorithm, profile)
    samples = [bench_once(args.algorithm, profile) for _ in range(args.runs)]
    row = {
        "language": "python",
        "algorithm": args.algorithm,
        "profile": args.profile,
        "parameters": profile,
        "runs": args.runs,
        "warmup": args.warmup,
        "median_ms": round(statistics.median(samples), 3),
        "p95_ms": round(percentile(samples, 0.95), 3),
        "samples_ms": [round(value, 3) for value in samples],
        "min_ms": round(min(samples), 3),
        "max_ms": round(max(samples), 3),
    }
    args.output.write_text(json.dumps(row, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
