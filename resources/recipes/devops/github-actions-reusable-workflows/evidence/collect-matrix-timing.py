"""Collect public job timing for the matrix output experiment."""

import json
import re
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONTRACT_DATASET = HERE / "workflow-call-contract-runs.json"
OUTPUT = HERE / "matrix-timing.json"
RUN_IDS = [51961776515, 51966153730]
API_ROOT = "https://api.github.com/repos/MathiasPaulenko/workflow-call-contract-consumer/actions/runs"


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def iso_z(value: datetime) -> str:
    return value.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def fetch_json(url: str) -> dict:
    request = urllib.request.Request(url, headers={"User-Agent": "stack-practices-evidence-collector"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def lane_for(name: str) -> tuple[str, str, int]:
    if "(fast," in name:
        return "fast", "fast", 4
    if "(slow," in name:
        return "slow", "slow", 12
    return "empty", "", 20


def observed_outputs() -> dict[int, str]:
    data = json.loads(CONTRACT_DATASET.read_text(encoding="utf-8"))
    matrix = next(item for item in data["scenarios"] if item["id"] == "matrix-output-aggregation")
    outputs = {}
    for line in matrix["evidence"]:
        direct = re.fullmatch(r"aggregated-output=(\w+)", line)
        comparison = re.fullmatch(r"comparison run (\d+): aggregated-output=(\w+)", line)
        if direct:
            outputs[int(matrix["runId"])] = direct.group(1)
        elif comparison:
            outputs[int(comparison.group(1))] = comparison.group(2)
    missing = [run_id for run_id in RUN_IDS if run_id not in outputs]
    if missing:
        raise RuntimeError(f"missing observed matrix outputs for {missing}")
    return outputs


def collect_run(run_id: int, observed_output: str) -> dict:
    url = f"{API_ROOT}/{run_id}/jobs?per_page=100"
    payload = fetch_json(url)
    fanout = []
    for job in payload["jobs"]:
        if not job["name"].startswith("fanout"):
            continue
        lane, label, sleep_seconds = lane_for(job["name"])
        started = parse_time(job["started_at"])
        completed = parse_time(job["completed_at"])
        fanout.append({
            "jobId": job["id"],
            "name": job["name"],
            "lane": lane,
            "label": label,
            "sleepSeconds": sleep_seconds,
            "conclusion": job["conclusion"],
            "startedAt": iso_z(started),
            "completedAt": iso_z(completed),
            "started": started,
            "completed": completed,
        })
    if len(fanout) != 3:
        raise RuntimeError(f"run {run_id}: expected 3 fanout jobs, got {len(fanout)}")
    origin = min(job["started"] for job in fanout)
    for job in fanout:
        job["startOffsetSeconds"] = int((job["started"] - origin).total_seconds())
        job["endOffsetSeconds"] = int((job["completed"] - origin).total_seconds())
        job["durationSeconds"] = int((job["completed"] - job["started"]).total_seconds())
        del job["started"]
        del job["completed"]
    lane_order = {"fast": 0, "slow": 1, "empty": 2}
    fanout.sort(key=lambda job: lane_order[job["lane"]])
    non_empty = [job for job in fanout if job["label"]]
    empty = next(job for job in fanout if job["lane"] == "empty")
    computed = max(non_empty, key=lambda job: job["endOffsetSeconds"])["label"]
    return {
        "runId": run_id,
        "url": f"https://github.com/MathiasPaulenko/workflow-call-contract-consumer/actions/runs/{run_id}",
        "apiUrl": url,
        "observedOutput": observed_output,
        "computedLastNonEmptyOutput": computed,
        "observedMatchesComputed": computed == observed_output,
        "emptyFinishedLast": all(empty["endOffsetSeconds"] >= job["endOffsetSeconds"] for job in fanout),
        "secondsFromFirstFanoutStart": max(job["endOffsetSeconds"] for job in fanout),
        "jobs": fanout,
    }


def main() -> None:
    outputs = observed_outputs()
    runs = [collect_run(run_id, outputs[run_id]) for run_id in RUN_IDS]
    if not all(run["observedMatchesComputed"] for run in runs):
        raise RuntimeError("computed completion order does not match the observed aggregate output")
    if not all(run["emptyFinishedLast"] for run in runs):
        raise RuntimeError("the empty cell did not finish last in one run")
    payload = {
        "source": "GitHub Actions REST API jobs endpoint, public repository metadata",
        "collectedAt": iso_z(datetime.now(timezone.utc)),
        "runs": runs,
    }
    OUTPUT.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {OUTPUT.name}: " + ", ".join(f"{run['runId']}={run['observedOutput']}" for run in runs))


if __name__ == "__main__":
    main()
