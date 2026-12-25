"""Small deterministic workload package exercised by the generated suites."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path


def unit_work(seed: int, iterations: int) -> int:
    """Run a deterministic integer mixing loop with two data-dependent branches."""
    value = seed & 0xFFFFFFFF
    for index in range(iterations):
        value = (value * 1664525 + index + 1013904223) & 0xFFFFFFFF
        if value & 0xFF000000:
            value ^= value >> 7
        else:
            value += index % 13
    return value


def io_work(directory: Path, seed: int, delay_seconds: float) -> str:
    """Write a deterministic payload after a controlled I/O-like wait."""
    time.sleep(delay_seconds)
    payload = {"seed": seed, "even": seed % 2 == 0, "bucket": seed % 7}
    target = directory / f"payload-{seed}.json"
    target.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
    return hashlib.sha256(target.read_bytes()).hexdigest()


def setup_work(seed: int, delay_seconds: float) -> int:
    """Simulate work that depends on an expensive session-scoped schema."""
    time.sleep(delay_seconds)
    if seed % 5 == 0:
        return seed * 3
    if seed % 2:
        return seed + 11
    return seed // 2
