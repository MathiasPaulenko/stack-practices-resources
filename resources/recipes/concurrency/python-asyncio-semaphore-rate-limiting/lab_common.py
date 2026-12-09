from __future__ import annotations

import csv
import json
import statistics
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "outputs"


@dataclass(slots=True)
class RequestEvent:
    scenario: str
    mechanism: str
    repetition: int
    request_id: int
    host: str
    enqueue_s: float
    acquire_wait_ms: float
    start_s: float
    end_s: float
    status: int
    error: str

    def as_dict(self) -> dict[str, Any]:
        return {
            "scenario": self.scenario,
            "mechanism": self.mechanism,
            "repetition": self.repetition,
            "request_id": self.request_id,
            "host": self.host,
            "enqueue_s": round(self.enqueue_s, 6),
            "acquire_wait_ms": round(self.acquire_wait_ms, 3),
            "start_s": round(self.start_s, 6),
            "end_s": round(self.end_s, 6),
            "status": self.status,
            "error": self.error,
        }


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_csv(path: Path, rows: Iterable[dict[str, Any]]) -> None:
    rows = list(rows)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def median(values: Iterable[float]) -> float:
    values = list(values)
    if not values:
        return 0.0
    return float(statistics.median(values))


def percentile(values: Iterable[float], percent: float) -> float:
    values = sorted(values)
    if not values:
        return 0.0
    if len(values) == 1:
        return float(values[0])
    position = (len(values) - 1) * percent / 100
    lower = int(position)
    upper = min(lower + 1, len(values) - 1)
    weight = position - lower
    return float(values[lower] * (1 - weight) + values[upper] * weight)


def round_row(row: dict[str, Any], digits: int = 3) -> dict[str, Any]:
    return {
        key: round(value, digits) if isinstance(value, float) else value
        for key, value in row.items()
    }


def monotonic() -> float:
    return time.perf_counter()
