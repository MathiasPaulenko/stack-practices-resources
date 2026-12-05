from __future__ import annotations

import argparse
import os
import sqlite3
import subprocess
import sys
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
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.background import BackgroundScheduler

from lab_common import (
    OUTPUT_DIR,
    listener_for,
    marker,
    parse_datetime,
    read_jsonl,
    sqlite_url,
    write_json,
)

LISTENER_MASK = (
    EVENT_JOB_SUBMITTED
    | EVENT_JOB_EXECUTED
    | EVENT_JOB_ERROR
    | EVENT_JOB_MISSED
    | EVENT_JOB_MAX_INSTANCES
)

CONFIGS = [
    {"name": "coalesce_true_grace10", "coalesce": True, "misfire_grace_time": 10},
    {"name": "coalesce_true_grace1", "coalesce": True, "misfire_grace_time": 1},
    {"name": "coalesce_false_grace10", "coalesce": False, "misfire_grace_time": 10},
    {"name": "coalesce_false_grace1", "coalesce": False, "misfire_grace_time": 1},
]

SEED_RUN_SECONDS = 2.2
INTERVAL_SECONDS = 2
RESUME_LAG_AFTER_FIRST_MISSED_SECONDS = 5.5
RESUME_WINDOW_SECONDS = 4.0


def build_scheduler(db_path: Path) -> BackgroundScheduler:
    return BackgroundScheduler(
        jobstores={"default": SQLAlchemyJobStore(url=sqlite_url(db_path))},
        timezone=timezone.utc,
    )


def seed(args: argparse.Namespace) -> None:
    events_path = args.events.resolve()
    marker(events_path, "seed", "seed_start", scenario=args.scenario)
    scheduler = build_scheduler(args.db)
    scheduler.add_listener(listener_for(events_path, "seed"), LISTENER_MASK)
    scheduler.add_job(
        "lab_jobs:write_tick",
        "interval",
        seconds=INTERVAL_SECONDS,
        id="tick",
        args=[str(events_path), "tick", "stored-job"],
        coalesce=args.coalesce,
        misfire_grace_time=args.grace,
        max_instances=1,
        replace_existing=True,
    )
    scheduler.start()
    time.sleep(SEED_RUN_SECONDS)
    marker(events_path, "seed", "seed_crash", scenario=args.scenario)
    os._exit(0)


def resume(args: argparse.Namespace) -> None:
    events_path = args.events.resolve()
    marker(events_path, "resume", "resume_start", scenario=args.scenario)
    scheduler = build_scheduler(args.db)
    scheduler.add_listener(listener_for(events_path, "resume"), LISTENER_MASK)
    scheduler.start()
    time.sleep(RESUME_WINDOW_SECONDS)
    marker(events_path, "resume", "resume_stop", scenario=args.scenario)
    scheduler.shutdown(wait=True)


def first_missed_timestamp(db_path: Path) -> float:
    connection = sqlite3.connect(db_path)
    try:
        row = connection.execute(
            "SELECT next_run_time FROM apscheduler_jobs WHERE id = ?", ("tick",)
        ).fetchone()
    finally:
        connection.close()
    if row is None or row[0] is None:
        raise RuntimeError(f"no stored next_run_time found in {db_path}")
    return float(row[0])


def wait_for_controlled_resume(db_path: Path) -> float:
    first_missed_at = first_missed_timestamp(db_path)
    resume_at = first_missed_at + RESUME_LAG_AFTER_FIRST_MISSED_SECONDS
    delay = resume_at - time.time()
    if delay > 0:
        time.sleep(delay)
    return resume_at


def display_arg(value: str) -> str:
    try:
        return str(Path(value).resolve().relative_to(ROOT))
    except (ValueError, OSError):
        return value


def run_worker(mode: str, args: list[str], log_path: Path) -> None:
    command = [sys.executable, str(Path(__file__).resolve()), mode, *args]
    completed = subprocess.run(command, capture_output=True, text=True, timeout=30)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        "$ " + " ".join(command) + "\n\n" + completed.stdout + completed.stderr,
        encoding="utf-8",
    )
    if completed.returncode != 0:
        raise RuntimeError(f"{mode} worker failed with exit code {completed.returncode}: {log_path}")


def summarize_scenario(events_path: Path, config: dict[str, Any]) -> dict[str, Any]:
    records = read_jsonl(events_path)
    markers = {
        record["marker"]: record
        for record in records
        if record.get("record_type") == "process_marker"
    }
    resume_start = parse_datetime(markers["resume_start"]["observed_at"])
    seed_crash = parse_datetime(markers["seed_crash"]["observed_at"])

    scheduler_events = [
        record
        for record in records
        if record.get("record_type") == "scheduler_event" and record.get("role") == "resume"
    ]
    executed = [record for record in scheduler_events if record.get("event") == "executed"]
    missed = [record for record in scheduler_events if record.get("event") == "missed"]
    submitted = [record for record in scheduler_events if record.get("event") == "submitted"]

    catchup_executed = [
        record
        for record in executed
        if parse_datetime(record["scheduled_run_time"]) < resume_start
    ]
    regular_executed = [
        record
        for record in executed
        if parse_datetime(record["scheduled_run_time"]) >= resume_start
    ]
    seed_job_runs = [
        record
        for record in records
        if record.get("record_type") == "job_execution"
        and parse_datetime(record["observed_at"]) < seed_crash
    ]
    resume_job_runs = [
        record
        for record in records
        if record.get("record_type") == "job_execution"
        and parse_datetime(record["observed_at"]) >= resume_start
    ]

    return {
        "scenario": config["name"],
        "coalesce": config["coalesce"],
        "misfire_grace_time": config["misfire_grace_time"],
        "offline_seconds_observed": round((resume_start - seed_crash).total_seconds(), 3),
        "seed_job_runs_before_crash": len(seed_job_runs),
        "resume_job_runs": len(resume_job_runs),
        "catchup_executions": len(catchup_executed),
        "regular_executions_after_resume": len(regular_executed),
        "missed_events": len(missed),
        "submitted_batches": len(submitted),
        "scheduled_times_in_submitted_batches": sum(
            len(record.get("scheduled_run_times", [])) for record in submitted
        ),
        "largest_submitted_batch": max(
            [len(record.get("scheduled_run_times", [])) for record in submitted] or [0]
        ),
    }


def run(output_dir: Path = OUTPUT_DIR) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for config in CONFIGS:
        name = config["name"]
        db_path = output_dir / f"misfire-{name}.sqlite"
        events_path = output_dir / f"misfire-{name}-events.jsonl"
        seed_log = output_dir / f"misfire-{name}-seed.log"
        resume_log = output_dir / f"misfire-{name}-resume.log"
        for path in (db_path, events_path, seed_log, resume_log):
            if path.exists():
                path.unlink()

        run_worker(
            "seed",
            [
                "--db",
                str(db_path),
                "--events",
                str(events_path),
                "--scenario",
                name,
                "--coalesce",
                str(config["coalesce"]).lower(),
                "--grace",
                str(config["misfire_grace_time"]),
            ],
            seed_log,
        )
        wait_for_controlled_resume(db_path)
        run_worker(
            "resume",
            [
                "--db",
                str(db_path),
                "--events",
                str(events_path),
                "--scenario",
                name,
            ],
            resume_log,
        )
        results.append(summarize_scenario(events_path, config))

    summary = {
        "experiment": "missed_runs_and_catchup",
        "apscheduler_version": "3.11.3",
        "python_version": "3.12.10",
        "seed_run_seconds": SEED_RUN_SECONDS,
        "interval_seconds": INTERVAL_SECONDS,
        "resume_lag_after_first_missed_seconds": RESUME_LAG_AFTER_FIRST_MISSED_SECONDS,
        "resume_window_seconds": RESUME_WINDOW_SECONDS,
        "notes": "EVENT_JOB_SUBMITTED can contain several candidate run times; EVENT_JOB_EXECUTED and EVENT_JOB_MISSED tell you what actually happened to each one.",
        "cases": results,
    }
    write_json(output_dir / "misfire-summary.json", summary)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="mode")

    seed_parser = subparsers.add_parser("seed")
    seed_parser.add_argument("--db", type=Path, required=True)
    seed_parser.add_argument("--events", type=Path, required=True)
    seed_parser.add_argument("--scenario", required=True)
    seed_parser.add_argument("--coalesce", required=True, choices=["true", "false"])
    seed_parser.add_argument("--grace", type=int, required=True)

    resume_parser = subparsers.add_parser("resume")
    resume_parser.add_argument("--db", type=Path, required=True)
    resume_parser.add_argument("--events", type=Path, required=True)
    resume_parser.add_argument("--scenario", required=True)

    run_parser = subparsers.add_parser("run")
    run_parser.add_argument("--output-dir", type=Path, default=OUTPUT_DIR)

    args = parser.parse_args()
    if args.mode == "seed":
        args.coalesce = args.coalesce == "true"
        seed(args)
    elif args.mode == "resume":
        resume(args)
    elif args.mode == "run":
        summary = run(args.output_dir)
        for case in summary["cases"]:
            print(
                f"{case['scenario']}: catchup={case['catchup_executions']} "
                f"missed={case['missed_events']} submitted_times={case['scheduled_times_in_submitted_batches']}"
            )
    else:
        parser.print_help()
        raise SystemExit(2)


if __name__ == "__main__":
    main()
