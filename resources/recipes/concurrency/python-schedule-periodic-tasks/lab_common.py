from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from apscheduler.events import (
    EVENT_JOB_ERROR,
    EVENT_JOB_EXECUTED,
    EVENT_JOB_MAX_INSTANCES,
    EVENT_JOB_MISSED,
    EVENT_JOB_SUBMITTED,
)

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "outputs"

EVENT_NAMES = {
    EVENT_JOB_EXECUTED: "executed",
    EVENT_JOB_ERROR: "error",
    EVENT_JOB_MISSED: "missed",
    EVENT_JOB_SUBMITTED: "submitted",
    EVENT_JOB_MAX_INSTANCES: "max_instances",
}

_WRITE_LOCK = threading.Lock()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def isoformat(value: datetime | None) -> str | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).isoformat(timespec="milliseconds")


def parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value).astimezone(timezone.utc)


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    line = json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
    with _WRITE_LOCK:
        with path.open("a", encoding="utf-8") as handle:
            handle.write(line)


def write_json(path: Path, data: dict[str, Any] | list[Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def marker(path: Path, role: str, event: str, **extra: Any) -> None:
    record = {
        "record_type": "process_marker",
        "role": role,
        "marker": event,
        "observed_at": isoformat(utcnow()),
        "pid": os.getpid(),
    }
    record.update(extra)
    append_jsonl(path, record)


def event_record(event: Any, role: str) -> dict[str, Any]:
    record: dict[str, Any] = {
        "record_type": "scheduler_event",
        "role": role,
        "observed_at": isoformat(utcnow()),
        "pid": os.getpid(),
        "event": EVENT_NAMES.get(event.code, str(event.code)),
        "event_code": event.code,
        "job_id": getattr(event, "job_id", None),
        "jobstore": getattr(event, "jobstore", None),
    }

    if hasattr(event, "scheduled_run_times"):
        record["scheduled_run_times"] = [isoformat(value) for value in event.scheduled_run_times]
    if hasattr(event, "scheduled_run_time"):
        record["scheduled_run_time"] = isoformat(event.scheduled_run_time)
    if getattr(event, "exception", None):
        record["exception"] = str(event.exception)
    return record


def listener_for(path: Path, role: str):
    def listener(event: Any) -> None:
        append_jsonl(path, event_record(event, role))

    return listener


def jobstore_counts(db_path: Path) -> dict[str, Any]:
    if not db_path.exists():
        return {"exists": False, "count": 0, "ids": []}

    connection = sqlite3.connect(db_path)
    try:
        rows = connection.execute("SELECT id FROM apscheduler_jobs ORDER BY id").fetchall()
    except sqlite3.OperationalError:
        return {"exists": True, "count": 0, "ids": []}
    finally:
        connection.close()

    return {"exists": True, "count": len(rows), "ids": [row[0] for row in rows]}


def sqlite_url(db_path: Path) -> str:
    return "sqlite:///" + db_path.resolve().as_posix()
