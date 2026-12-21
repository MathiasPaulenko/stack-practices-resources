"""Fetch per-step timing for the verified test jobs from the GitHub API.

Reads job ids from matrix-service-runs.json, pulls each job object from the
public GitHub Actions API, and writes matrix-service-step-timing.json with
per-step durations. Works unauthenticated against the public repository;
set GITHUB_TOKEN to raise the rate limit.
"""

import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "matrix-service-runs.json"
TARGET = HERE / "matrix-service-step-timing.json"
REPO = "MathiasPaulenko/stack-practices-resources"


def fetch_job(job_id: int) -> dict:
    url = f"https://api.github.com/repos/{REPO}/actions/jobs/{job_id}"
    request = urllib.request.Request(url)
    request.add_header("Accept", "application/vnd.github+json")
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request) as response:
        return json.loads(response.read().decode("utf-8"))


def seconds(start: str, end: str) -> float:
    fmt = "%Y-%m-%dT%H:%M:%SZ"
    start_dt = datetime.strptime(start, fmt).replace(tzinfo=timezone.utc)
    end_dt = datetime.strptime(end, fmt).replace(tzinfo=timezone.utc)
    return (end_dt - start_dt).total_seconds()


def main() -> None:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    jobs_out = []
    for run in data["runs"]:
        for job in run["jobs"]:
            if job.get("durationSeconds") is None:
                continue
            payload = fetch_job(job["id"])
            steps = []
            for step in payload["steps"]:
                if not step.get("started_at") or not step.get("completed_at"):
                    continue
                duration = seconds(step["started_at"], step["completed_at"])
                steps.append({
                    "number": step["number"],
                    "name": step["name"],
                    "durationSeconds": duration,
                })
            jobs_out.append({
                "scenario": run["scenario"],
                "runId": run["runId"],
                "jobId": job["id"],
                "name": payload["name"],
                "startedAt": payload["started_at"],
                "completedAt": payload["completed_at"],
                "durationSeconds": job["durationSeconds"],
                "steps": steps,
            })
            print(f"fetched {payload['name']} ({job['id']}): {len(steps)} steps")

    out = {
        "methodology": {
            "fetchedAt": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "source": f"https://api.github.com/repos/{REPO}/actions/jobs/<id>",
            "note": "Per-step durations of the successful verification test jobs, fetched from the GitHub Actions API. Step durations use second resolution as returned by the API.",
        },
        "jobs": jobs_out,
    }
    TARGET.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {TARGET.name} with {len(jobs_out)} jobs")


if __name__ == "__main__":
    main()
