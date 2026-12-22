"""Capture live pagination timing and validation evidence for the demo run."""

import csv
import hashlib
import json
import os
import sys
import tempfile
import time
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

import table_scraper

TARGET_URL = "https://www.scrapethissite.com/pages/forms/?page_num=1"
SUCCESS_COMMAND = (
    'python table_scraper.py "https://www.scrapethissite.com/pages/forms/?page_num=1" '
    "--max-pages 3 --delay 1 --parser lxml "
    "--required team_name --min-rows 75 -o demo-output.csv"
)
FAILURE_COMMAND = (
    'python table_scraper.py "https://www.scrapethissite.com/pages/forms/?page_num=1" '
    "--max-pages 1 --delay 1 --parser lxml "
    "--required team_name --min-rows 26 -o validation-output.csv"
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def run_cli(argv: list[str]) -> dict[str, object]:
    stdout = StringIO()
    stderr = StringIO()
    with redirect_stdout(stdout), redirect_stderr(stderr):
        exit_code = table_scraper.main(argv)
    return {
        "exitCode": exit_code,
        "stdout": stdout.getvalue(),
        "stderr": stderr.getvalue(),
    }


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def csv_row_count(path: Path) -> int:
    with path.open(newline="", encoding="utf-8-sig") as handle:
        return sum(1 for _ in csv.DictReader(handle))


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_request_csv(path: Path, events: list[dict[str, object]]) -> None:
    fieldnames = [
        "run",
        "sequence",
        "url",
        "started_at",
        "start_offset_seconds",
        "duration_seconds",
        "idle_since_previous_response_seconds",
        "status_code",
        "response_bytes",
        "user_agent",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for event in events:
            writer.writerow(
                {
                    "run": event["run"],
                    "sequence": event["sequence"],
                    "url": event["url"],
                    "started_at": event["startedAt"],
                    "start_offset_seconds": event["startOffsetSeconds"],
                    "duration_seconds": event["durationSeconds"],
                    "idle_since_previous_response_seconds": event[
                        "idleSincePreviousResponseSeconds"
                    ],
                    "status_code": event["statusCode"],
                    "response_bytes": event["responseBytes"],
                    "user_agent": event["userAgent"],
                }
            )


def main() -> int:
    events: list[dict[str, object]] = []
    active_run = "success"
    first_started: dict[str, float] = {}
    last_finished: dict[str, float] = {}
    original_get = requests.Session.get

    def observed_get(self, url, **kwargs):
        started_monotonic = time.monotonic()
        started_at = utc_now()
        run_first = first_started.setdefault(active_run, started_monotonic)
        previous_finished = last_finished.get(active_run)
        response = original_get(self, url, **kwargs)
        finished_monotonic = time.monotonic()
        last_finished[active_run] = finished_monotonic
        run_events = [event for event in events if event["run"] == active_run]
        events.append(
            {
                "run": active_run,
                "sequence": len(run_events) + 1,
                "url": response.url,
                "startedAt": started_at,
                "startOffsetSeconds": round(started_monotonic - run_first, 3),
                "durationSeconds": round(finished_monotonic - started_monotonic, 3),
                "idleSincePreviousResponseSeconds": (
                    None
                    if previous_finished is None
                    else round(started_monotonic - previous_finished, 3)
                ),
                "statusCode": response.status_code,
                "responseBytes": len(response.content),
                "userAgent": self.headers.get("User-Agent", ""),
            }
        )
        return response

    success_args = [
        TARGET_URL,
        "--max-pages",
        "3",
        "--delay",
        "1",
        "--parser",
        "lxml",
        "--required",
        "team_name",
        "--min-rows",
        "75",
        "-o",
        "demo-output.csv",
    ]

    old_cwd = Path.cwd()
    requests.Session.get = observed_get
    try:
        os.chdir(HERE)
        success = run_cli(success_args)
        active_run = "validationFailure"
        with tempfile.TemporaryDirectory() as temp_dir:
            validation_output = Path(temp_dir) / "validation-output.csv"
            failure_args = [
                TARGET_URL,
                "--max-pages",
                "1",
                "--delay",
                "1",
                "--parser",
                "lxml",
                "--required",
                "team_name",
                "--min-rows",
                "26",
                "-o",
                "validation-output.csv",
            ]
            os.chdir(temp_dir)
            try:
                failure = run_cli(failure_args)
            finally:
                os.chdir(HERE)
            failure["outputWritten"] = validation_output.exists()
    finally:
        requests.Session.get = original_get
        os.chdir(old_cwd)

    if success["exitCode"] != 0:
        raise RuntimeError(f"success probe failed: {success['stderr']}")
    if failure["exitCode"] != 1 or "expected at least 26" not in str(failure["stderr"]):
        raise RuntimeError(f"validation probe did not fail as expected: {failure}")

    output_path = HERE / "demo-output.csv"
    success_events = [event for event in events if event["run"] == "success"]
    failure_events = [event for event in events if event["run"] == "validationFailure"]
    measured_at = utc_now()

    (HERE / "demo-terminal.txt").write_text(
        f"$ {SUCCESS_COMMAND}\n{success['stdout']}",
        encoding="utf-8",
        newline="\n",
    )
    (HERE / "validation-failure-terminal.txt").write_text(
        f"$ {FAILURE_COMMAND}\n{failure['stderr']}",
        encoding="utf-8",
        newline="\n",
    )
    write_request_csv(HERE / "pagination-probe-requests.csv", events)
    write_json(
        HERE / "pagination-probe.json",
        {
            "measuredAt": measured_at,
            "target": TARGET_URL,
            "pythonVersion": sys.version.split()[0],
            "success": {
                "command": SUCCESS_COMMAND,
                "exitCode": success["exitCode"],
                "stdout": success["stdout"],
                "stderr": success["stderr"],
                "outputCsv": "evidence/demo-output.csv",
                "outputSha256": sha256(output_path),
                "rowCount": csv_row_count(output_path),
                "requests": success_events,
            },
            "validationFailure": {
                "command": FAILURE_COMMAND,
                "exitCode": failure["exitCode"],
                "stdout": failure["stdout"],
                "stderr": failure["stderr"],
                "outputWritten": failure["outputWritten"],
                "requests": failure_events,
            },
        },
    )
    print(f"captured {len(success_events)} successful requests and 1 validation failure")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
