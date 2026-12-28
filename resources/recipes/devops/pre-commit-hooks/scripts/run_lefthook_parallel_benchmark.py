import csv
import json
import platform
import statistics
import sys
import time
from pathlib import Path

from lab_common import RESULTS, SCRATCH, git, measured_at, node_versions, run
from run_benchmark import RUNS, WARMUPS, configure_manager, prepare_repo

COUNTS = [1, 5, 50]
MODES = ["serial", "parallel"]


def helper_command(count, mode):
    script = Path(__file__).resolve().parent / "lefthook_parallel_prepare.py"
    return f"{sys.executable} {script} {count} {mode}"


def prepare_once(repo, count, mode):
    script = Path(__file__).resolve().parent / "lefthook_parallel_prepare.py"
    result = run([sys.executable, str(script), str(count), mode], repo)
    if result["exitCode"] != 0:
        raise RuntimeError(f"parallel prepare failed for {mode}/{count}:\n{result['output']}")


def conclude_once(repo):
    script = Path(__file__).resolve().parent / "bench_conclude.py"
    result = run([sys.executable, str(script)], repo)
    if result["exitCode"] != 0:
        raise RuntimeError("benchmark conclude failed:\n" + result["output"])


def timed_single_commit(repo, count, mode):
    prepare_once(repo, count, mode)
    start = time.perf_counter()
    result = git(repo, "commit", "-m", "bench: lefthook cold observation")
    elapsed = time.perf_counter() - start
    conclude_once(repo)
    if result["exitCode"] != 0:
        raise RuntimeError(f"lefthook {mode}/{count} cold commit failed:\n{result['output']}")
    return elapsed


def run_hyperfine(repo, mode, count):
    export = SCRATCH / f"hyperfine-lefthook-{mode}-{count}.json"
    if export.exists():
        export.unlink()
    command = [
        "hyperfine",
        "--runs",
        str(RUNS),
        "--warmup",
        str(WARMUPS),
        "--prepare",
        helper_command(count, mode),
        "--conclude",
        f"{sys.executable} {Path(__file__).resolve().parent / 'bench_conclude.py'}",
        "--export-json",
        str(export),
        'git commit -m "bench: lefthook read-only"',
    ]
    result = run(command, repo, timeout=600)
    if result["exitCode"] != 0 or not export.exists():
        raise RuntimeError(f"hyperfine failed for lefthook {mode}/{count}:\n{result['output']}")
    payload = json.loads(export.read_text(encoding="utf-8"))
    item = payload["results"][0]
    times = [measurement["time_wall_clock"]["value"] for measurement in item["measurements"]]
    return {
        "command": item["command"],
        "times": times,
        "mean": statistics.mean(times),
        "median": statistics.median(times),
        "stddev": statistics.stdev(times) if len(times) > 1 else 0,
        "min": min(times),
        "max": max(times),
    }


def write_csv(rows):
    fieldnames = ["mode", "files", "coldSeconds", "meanSeconds", "medianSeconds", "stddevSeconds", "minSeconds", "maxSeconds", "runs"]
    with (RESULTS / "lefthook-parallel-benchmark.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row[key] for key in fieldnames})


def main():
    repo = SCRATCH / "benchmark-node"
    prepare_repo(repo)
    configure_manager(repo, "lefthook", None)
    rows = []
    for mode in MODES:
        for count in COUNTS:
            cold = timed_single_commit(repo, count, mode)
            stats = run_hyperfine(repo, mode, count)
            row = {
                "mode": mode,
                "files": count,
                "coldSeconds": round(cold, 6),
                "meanSeconds": round(stats["mean"], 6),
                "medianSeconds": round(stats["median"], 6),
                "stddevSeconds": round(stats["stddev"], 6),
                "minSeconds": round(stats["min"], 6),
                "maxSeconds": round(stats["max"], 6),
                "times": [round(value, 6) for value in stats["times"]],
                "runs": len(stats["times"]),
                "command": stats["command"],
            }
            rows.append(row)
            print(mode, count, round(stats["median"], 3))
    payload = {
        "methodology": {
            "measuredAt": measured_at(),
            "os": platform.platform(),
            "workload": "Warm git commit runs over the same generated JavaScript fixture as the hook-manager benchmark. Both lefthook jobs are read-only: eslint without --fix and prettier --check. That is the case where parallel execution is safe because neither job writes the files the other job reads.",
            "runs": RUNS,
            "warmups": WARMUPS,
            "reset": "Each hyperfine prepare writes the mode-specific lefthook.yml, mutates and stages the target files; preparation and reset time are excluded from measurement.",
        },
        "versions": {**node_versions(), "lefthook": json.loads((repo / "node_modules" / "lefthook" / "package.json").read_text(encoding="utf-8"))["version"]},
        "rows": rows,
    }
    (RESULTS / "lefthook-parallel-benchmark.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    write_csv(rows)
    print(f"rows={len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
