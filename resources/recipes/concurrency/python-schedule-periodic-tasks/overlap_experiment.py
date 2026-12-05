from __future__ import annotations

import argparse
import os
import threading
import time
from datetime import timezone
from pathlib import Path
from typing import Any

from apscheduler.events import (
    EVENT_JOB_ERROR,
    EVENT_JOB_EXECUTED,
    EVENT_JOB_MAX_INSTANCES,
    EVENT_JOB_MISSED,
    EVENT_JOB_SUBMITTED,
)
from apscheduler.schedulers.background import BackgroundScheduler

from lab_common import OUTPUT_DIR, append_jsonl, isoformat, listener_for, marker, read_jsonl, utcnow, write_json

JOB_DURATION_SECONDS = 2.5
INTERVAL_SECONDS = 1
WINDOW_SECONDS = 8.4


class SlowJob:
    def __init__(self, output_path: Path, role: str) -> None:
        self.output_path = output_path
        self.role = role
        self.active = 0
        self.max_active = 0
        self.thread_ids: set[int] = set()
        self.lock = threading.Lock()

    def run(self) -> None:
        thread_id = threading.get_ident()
        with self.lock:
            self.active += 1
            self.max_active = max(self.max_active, self.active)
            active_at_start = self.active
            self.thread_ids.add(thread_id)

        append_jsonl(
            self.output_path,
            {
                "record_type": "job_start",
                "role": self.role,
                "observed_at": isoformat(utcnow()),
                "pid": os.getpid(),
                "thread_id": thread_id,
                "active_at_start": active_at_start,
            },
        )
        time.sleep(JOB_DURATION_SECONDS)
        with self.lock:
            self.active -= 1
            active_at_end = self.active

        append_jsonl(
            self.output_path,
            {
                "record_type": "job_end",
                "role": self.role,
                "observed_at": isoformat(utcnow()),
                "pid": os.getpid(),
                "thread_id": thread_id,
                "active_at_end": active_at_end,
            },
        )


def run_case(max_instances: int, output_path: Path) -> dict[str, Any]:
    role = f"max_instances_{max_instances}"
    marker(output_path, role, "case_start", max_instances=max_instances)
    job = SlowJob(output_path, role)
    scheduler = BackgroundScheduler(timezone=timezone.utc)
    scheduler.add_listener(
        listener_for(output_path, role),
        EVENT_JOB_SUBMITTED
        | EVENT_JOB_EXECUTED
        | EVENT_JOB_ERROR
        | EVENT_JOB_MISSED
        | EVENT_JOB_MAX_INSTANCES,
    )
    scheduler.add_job(
        job.run,
        "interval",
        seconds=INTERVAL_SECONDS,
        id="slow-job",
        max_instances=max_instances,
        coalesce=True,
        misfire_grace_time=10,
    )
    scheduler.start()
    time.sleep(WINDOW_SECONDS)
    scheduler.shutdown(wait=True)
    marker(output_path, role, "case_end", max_instances=max_instances)

    return {
        "role": role,
        "max_instances": max_instances,
        "max_concurrent_observed": job.max_active,
        "thread_ids_observed": len(job.thread_ids),
    }


def summarize(output_path: Path, case_results: list[dict[str, Any]]) -> dict[str, Any]:
    records = read_jsonl(output_path)
    cases = []
    for result in case_results:
        role = result["role"]
        scheduler_events = [
            record
            for record in records
            if record.get("record_type") == "scheduler_event" and record.get("role") == role
        ]
        submitted = [record for record in scheduler_events if record.get("event") == "submitted"]
        rejected = [record for record in scheduler_events if record.get("event") == "max_instances"]
        executed = [record for record in scheduler_events if record.get("event") == "executed"]
        missed = [record for record in scheduler_events if record.get("event") == "missed"]
        errors = [record for record in scheduler_events if record.get("event") == "error"]

        cases.append(
            {
                **result,
                "interval_seconds": INTERVAL_SECONDS,
                "job_duration_seconds": JOB_DURATION_SECONDS,
                "window_seconds": WINDOW_SECONDS,
                "accepted_submissions": len(submitted),
                "rejected_by_max_instances": len(rejected),
                "executed_runs": len(executed),
                "missed_runs": len(missed),
                "errors": len(errors),
                "scheduled_times_rejected": sum(len(record.get("scheduled_run_times", [])) for record in rejected),
            }
        )

    return {
        "experiment": "overlap_inside_one_scheduler",
        "apscheduler_version": "3.11.3",
        "python_version": "3.12.10",
        "notes": "A submission accepted by the scheduler is not the same thing as an execution; use EXECUTED/MISSED events for the final outcome.",
        "cases": cases,
    }


def run(output_dir: Path = OUTPUT_DIR) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    events_path = output_dir / "overlap-events.jsonl"
    summary_path = output_dir / "overlap-summary.json"
    for path in (events_path, summary_path):
        if path.exists():
            path.unlink()

    case_results = [run_case(1, events_path), run_case(3, events_path)]
    summary = summarize(events_path, case_results)
    write_json(summary_path, summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)
    args = parser.parse_args()
    summary = run(args.output_dir)
    for case in summary["cases"]:
        print(
            f"max_instances={case['max_instances']}: "
            f"accepted={case['accepted_submissions']} rejected={case['rejected_by_max_instances']} "
            f"executed={case['executed_runs']} max_concurrent={case['max_concurrent_observed']}"
        )


if __name__ == "__main__":
    main()
