from __future__ import annotations

import json
import logging
import os
from datetime import timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from apscheduler.events import (
    EVENT_JOB_ERROR,
    EVENT_JOB_EXECUTED,
    EVENT_JOB_MAX_INSTANCES,
    EVENT_JOB_MISSED,
    EVENT_JOB_SUBMITTED,
)
from apscheduler.executors.pool import ThreadPoolExecutor
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.schedulers.blocking import BlockingScheduler

from lab_common import ROOT, event_record, isoformat, utcnow

logger = logging.getLogger("production_scheduler")

DEFAULT_HEARTBEAT_PATH = ROOT / "outputs" / "scheduler-heartbeat.json"


def write_heartbeat(path: str) -> None:
    heartbeat_path = Path(path)
    heartbeat_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "pid": os.getpid(),
        "observed_at": isoformat(utcnow()),
    }
    temporary_path = heartbeat_path.with_suffix(".tmp")
    temporary_path.write_text(json.dumps(payload) + "\n", encoding="utf-8")
    os.replace(temporary_path, heartbeat_path)


def execution_listener(event) -> None:
    logger.info(json.dumps(event_record(event, "production"), sort_keys=True))


def submission_listener(event) -> None:
    logger.info(json.dumps(event_record(event, "production"), sort_keys=True))


def build_scheduler(database_url: str, timezone_name: str = "UTC") -> BlockingScheduler:
    scheduler = BlockingScheduler(
        jobstores={"default": SQLAlchemyJobStore(url=database_url)},
        executors={"default": ThreadPoolExecutor(10)},
        job_defaults={
            "coalesce": True,
            "max_instances": 1,
            "misfire_grace_time": 300,
        },
        timezone=ZoneInfo(timezone_name),
    )
    scheduler.add_listener(
        execution_listener,
        EVENT_JOB_EXECUTED | EVENT_JOB_ERROR | EVENT_JOB_MISSED,
    )
    scheduler.add_listener(
        submission_listener,
        EVENT_JOB_SUBMITTED | EVENT_JOB_MAX_INSTANCES,
    )
    return scheduler


def register_jobs(scheduler: BlockingScheduler, heartbeat_path: Path) -> None:
    scheduler.add_job(
        "production_scheduler:write_heartbeat",
        "interval",
        seconds=10,
        id="scheduler-heartbeat",
        args=[str(heartbeat_path)],
        replace_existing=True,
        coalesce=True,
        max_instances=1,
        misfire_grace_time=30,
    )


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    database_url = os.environ.get(
        "SCHEDULER_DATABASE_URL",
        "sqlite:///" + (ROOT / "outputs" / "production-jobs.sqlite").as_posix(),
    )
    heartbeat_path = Path(os.environ.get("SCHEDULER_HEARTBEAT_PATH", str(DEFAULT_HEARTBEAT_PATH)))
    timezone_name = os.environ.get("SCHEDULER_TIMEZONE", "UTC")

    scheduler = build_scheduler(database_url, timezone_name)
    register_jobs(scheduler, heartbeat_path)
    logger.info("starting dedicated scheduler pid=%s timezone=%s", os.getpid(), timezone_name)
    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("stopping scheduler")
        scheduler.shutdown(wait=True)


if __name__ == "__main__":
    main()
