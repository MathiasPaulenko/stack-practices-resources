from __future__ import annotations

import argparse
import subprocess
import sys
import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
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

from lab_common import OUTPUT_DIR, listener_for, marker, read_jsonl, write_json

LISTENER_MASK = (
    EVENT_JOB_SUBMITTED
    | EVENT_JOB_EXECUTED
    | EVENT_JOB_ERROR
    | EVENT_JOB_MISSED
    | EVENT_JOB_MAX_INSTANCES
)
WINDOW_AFTER_START_SECONDS = 5.8


def next_whole_second(delay_seconds: int = 3) -> datetime:
    return (datetime.now(timezone.utc) + timedelta(seconds=delay_seconds)).replace(microsecond=0)


def worker(args: argparse.Namespace) -> None:
    events_path = args.output_dir / f"duplicate-worker-{args.index}-events.jsonl"
    start_at = datetime.fromisoformat(args.start_at).astimezone(timezone.utc)
    deadline = start_at + timedelta(seconds=WINDOW_AFTER_START_SECONDS)

    marker(events_path, f"worker_{args.index}", "worker_start", worker_index=args.index)
    scheduler = BackgroundScheduler(timezone=timezone.utc)
    scheduler.add_listener(listener_for(events_path, f"worker_{args.index}"), LISTENER_MASK)
    scheduler.add_job(
        "lab_jobs:write_tick",
        "interval",
        seconds=1,
        start_date=start_at,
        id="nightly-cleanup",
        args=[str(events_path), "nightly-cleanup", f"worker_{args.index}"],
        max_instances=1,
        coalesce=True,
        misfire_grace_time=10,
    )
    scheduler.start()

    while datetime.now(timezone.utc) < deadline:
        time.sleep(0.1)
    marker(events_path, f"worker_{args.index}", "worker_stop", worker_index=args.index)
    scheduler.shutdown(wait=True)


def wait_for_process(process: subprocess.Popen[str], log_path: Path) -> None:
    stdout, stderr = process.communicate(timeout=25)
    log_path.write_text(stdout + stderr, encoding="utf-8")
    if process.returncode != 0:
        raise RuntimeError(f"duplicate worker failed with exit code {process.returncode}: {log_path}")


def summarize(output_dir: Path) -> dict[str, Any]:
    all_records = []
    worker_files = sorted(output_dir.glob("duplicate-worker-*-events.jsonl"))
    for path in worker_files:
        all_records.extend(read_jsonl(path))

    executions_by_time: dict[str, set[int]] = defaultdict(set)
    execution_count_by_pid: dict[int, int] = defaultdict(int)
    for record in all_records:
        if record.get("record_type") != "scheduler_event" or record.get("event") != "executed":
            continue
        scheduled = record.get("scheduled_run_time")
        if scheduled:
            executions_by_time[scheduled].add(record["pid"])
            execution_count_by_pid[record["pid"]] += 1

    duplicated_slots = [
        {
            "scheduled_run_time": scheduled,
            "pid_count": len(pids),
            "pids": sorted(pids),
        }
        for scheduled, pids in sorted(executions_by_time.items())
        if len(pids) > 1
    ]

    return {
        "experiment": "duplicate_schedulers_in_two_processes",
        "apscheduler_version": "3.11.3",
        "python_version": "3.12.10",
        "worker_count": len(worker_files),
        "window_after_start_seconds": WINDOW_AFTER_START_SECONDS,
        "execution_count_by_pid": {str(pid): count for pid, count in sorted(execution_count_by_pid.items())},
        "scheduled_slots_observed": len(executions_by_time),
        "slots_executed_by_multiple_pids": len(duplicated_slots),
        "duplicated_slots": duplicated_slots,
    }


def run(output_dir: Path = OUTPUT_DIR) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    for path in output_dir.glob("duplicate-worker-*"):
        if path.is_file():
            path.unlink()

    start_at = next_whole_second()
    processes = []
    for index in (1, 2):
        command = [
            sys.executable,
            str(Path(__file__).resolve()),
            "worker",
            "--index",
            str(index),
            "--output-dir",
            str(output_dir),
            "--start-at",
            start_at.isoformat(),
        ]
        processes.append((index, subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)))

    for index, process in processes:
        wait_for_process(process, output_dir / f"duplicate-worker-{index}.log")

    summary = summarize(output_dir)
    summary["aligned_start_at"] = start_at.isoformat(timespec="milliseconds")
    write_json(output_dir / "duplicate-summary.json", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="mode")

    worker_parser = subparsers.add_parser("worker")
    worker_parser.add_argument("--index", type=int, required=True)
    worker_parser.add_argument("--output-dir", type=Path, required=True)
    worker_parser.add_argument("--start-at", required=True)

    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)

    args = parser.parse_args()
    if args.mode == "worker":
        worker(args)
    elif args.mode == "run":
        summary = run(args.output_dir)
        print(
            f"workers={summary['worker_count']} slots={summary['scheduled_slots_observed']} "
            f"multi_pid_slots={summary['slots_executed_by_multiple_pids']}"
        )
    else:
        parser.print_help()
        raise SystemExit(2)


if __name__ == "__main__":
    main()
