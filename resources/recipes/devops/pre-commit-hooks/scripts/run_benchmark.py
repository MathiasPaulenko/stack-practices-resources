import csv
import json
import platform
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path

from lab_common import (
    ROOT,
    SCRATCH,
    RESULTS,
    copy_node_template,
    git,
    init_git_repo,
    measured_at,
    node_versions,
    run,
    write_lf,
)

COUNTS = [1, 5, 50]
RUNS = 7
WARMUPS = 2
MANAGERS = ["husky-lint-staged", "simple-git-hooks", "lefthook", "pre-commit-framework"]


def precommit_binary():
    venv = SCRATCH / "benchmark-venv"
    if sys.platform.startswith("win"):
        binary = venv / "Scripts" / "pre-commit.exe"
        python = venv / "Scripts" / "python.exe"
    else:
        binary = venv / "bin" / "pre-commit"
        python = venv / "bin" / "python"
    if binary.exists():
        return binary
    subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True)
    subprocess.run([str(python), "-m", "pip", "install", "-q", "pre-commit==4.7.0"], check=True)
    return binary


def prepare_repo(repo):
    copy_node_template(repo)
    commit_msg = repo / ".husky" / "commit-msg"
    if commit_msg.exists():
        commit_msg.unlink()
    init_git_repo(repo)
    install = run("npm ci --no-audit --no-fund", repo, timeout=180)
    if install["exitCode"] != 0:
        raise RuntimeError("npm ci failed:\n" + install["output"])
    write_manager_configs(repo)
    extras = run(
        "npm install --no-save --no-audit --no-fund simple-git-hooks@2.14.0 lefthook@2.3.3",
        repo,
        timeout=180,
    )
    if extras["exitCode"] != 0:
        raise RuntimeError("benchmark extras install failed:\n" + extras["output"])
    bench_dir = repo / "src" / "bench"
    bench_dir.mkdir(parents=True)
    for index in range(50):
        write_lf(bench_dir / f"file-{index:02d}.js", f"export const value{index} = 0;\n")
    git(repo, "add", ".")
    baseline = git(repo, "commit", "-m", "chore: benchmark baseline")
    if baseline["exitCode"] != 0:
        raise RuntimeError("benchmark baseline failed:\n" + baseline["output"])


def write_manager_configs(repo):
    write_lf(repo / ".simple-git-hooks.json", '{\n  "pre-commit": "npx lint-staged"\n}\n')
    write_lf(
        repo / "lefthook.yml",
        "pre-commit:\n  parallel: false\n  jobs:\n    - name: eslint\n      glob: \"*.{js,mjs,cjs}\"\n      run: npx eslint --fix {staged_files}\n      stage_fixed: true\n    - name: prettier\n      glob: \"*.{js,mjs,cjs}\"\n      run: npx prettier --write {staged_files}\n      stage_fixed: true\n",
    )
    write_lf(
        repo / ".pre-commit-local.yaml",
        "repos:\n  - repo: local\n    hooks:\n      - id: eslint-fix\n        name: eslint --fix\n        entry: npx eslint --fix\n        language: system\n        types: [javascript]\n      - id: prettier-write\n        name: prettier --write\n        entry: npx prettier --write\n        language: system\n        types: [javascript]\n",
    )


def configure_manager(repo, manager, precommit):
    if manager == "husky-lint-staged":
        git(repo, "config", "core.hooksPath", ".husky/_")
        return
    git(repo, "config", "--unset", "core.hooksPath")
    if manager == "simple-git-hooks":
        result = run("npx simple-git-hooks", repo, timeout=60)
    elif manager == "lefthook":
        result = run("npx lefthook install", repo, timeout=60)
    elif manager == "pre-commit-framework":
        result = run([str(precommit), "install", "--overwrite", "-c", ".pre-commit-local.yaml"], repo, timeout=60)
    else:
        raise ValueError(manager)
    if result["exitCode"] != 0:
        raise RuntimeError(f"{manager} install failed:\n{result['output']}")


def helper_command(script_name, count=None):
    script = ROOT / "scripts" / script_name
    suffix = f" {count}" if count is not None else ""
    return f"{sys.executable} {script}{suffix}"


def timed_single_commit(repo, count, commit_args=None):
    prepare = run([sys.executable, str(ROOT / "scripts" / "bench_prepare.py"), str(count)], repo)
    if prepare["exitCode"] != 0:
        raise RuntimeError("benchmark prepare failed:\n" + prepare["output"])
    start = time.perf_counter()
    args = commit_args or ["commit", "-m", "bench: cold observation"]
    result = git(repo, *args)
    elapsed = time.perf_counter() - start
    conclude = run([sys.executable, str(ROOT / "scripts" / "bench_conclude.py")], repo)
    if conclude["exitCode"] != 0:
        raise RuntimeError("benchmark conclude failed:\n" + conclude["output"])
    if result["exitCode"] != 0:
        raise RuntimeError("benchmark commit failed:\n" + result["output"])
    return elapsed


def run_hyperfine(repo, manager, count, measured_command=None):
    export = SCRATCH / f"hyperfine-{manager}-{count}.json"
    if export.exists():
        export.unlink()
    command = [
        "hyperfine",
        "--runs",
        str(RUNS),
        "--warmup",
        str(WARMUPS),
        "--prepare",
        helper_command("bench_prepare.py", count),
        "--conclude",
        helper_command("bench_conclude.py"),
        "--export-json",
        str(export),
        measured_command or 'git commit -m "bench: measure"',
    ]
    result = run(command, repo, timeout=600)
    if result["exitCode"] != 0 or not export.exists():
        raise RuntimeError(f"hyperfine failed for {manager}/{count}:\n{result['output']}")
    payload = json.loads(export.read_text(encoding="utf-8"))
    result = payload["results"][0]
    if "mean" in result:
        return result
    times = [item["time_wall_clock"]["value"] for item in result["measurements"]]
    return {
        "command": result["command"],
        "mean": statistics.mean(times),
        "median": statistics.median(times),
        "stddev": statistics.stdev(times) if len(times) > 1 else 0,
        "min": min(times),
        "max": max(times),
        "times": times,
    }


def measure_no_hook(repo):
    rows = []
    empty_hooks = SCRATCH / "empty-hooks"
    empty_hooks.mkdir(exist_ok=True)
    for count in COUNTS:
        cold = timed_single_commit(
            repo,
            count,
            commit_args=["-c", "core.hooksPath=../empty-hooks", "commit", "-m", "bench: cold observation"],
        )
        stats = run_hyperfine(
            repo,
            "no-hook",
            count,
            measured_command='git -c core.hooksPath=../empty-hooks commit -m "bench: measure"',
        )
        rows.append((count, cold, stats))
    return rows


def node_package_version(repo, package):
    path = repo / "node_modules" / package / "package.json"
    if not path.exists():
        return "unknown"
    return json.loads(path.read_text(encoding="utf-8"))["version"]


def baseline_row(count, cold, stats):
    return {
        "manager": "no-hook",
        "files": count,
        "coldSeconds": round(cold, 6),
        "meanSeconds": round(stats["mean"], 6),
        "medianSeconds": round(stats["median"], 6),
        "stddevSeconds": round(stats["stddev"], 6),
        "minSeconds": round(stats["min"], 6),
        "maxSeconds": round(stats["max"], 6),
        "times": [round(value, 6) for value in stats.get("times", [])],
        "runs": len(stats.get("times", [])) or RUNS,
    }


def write_csv(rows):
    with (RESULTS / "benchmark.csv").open("w", newline="", encoding="utf-8") as fh:
        fieldnames = [
            "manager",
            "files",
            "coldSeconds",
            "meanSeconds",
            "medianSeconds",
            "stddevSeconds",
            "minSeconds",
            "maxSeconds",
            "runs",
        ]
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row[key] for key in fieldnames})


def run_baseline_only():
    repo = SCRATCH / "benchmark-node"
    if not repo.exists():
        raise RuntimeError("benchmark-node does not exist; run the full benchmark first")
    payload_path = RESULTS / "benchmark.json"
    payload = json.loads(payload_path.read_text(encoding="utf-8"))
    baseline_rows = [baseline_row(count, cold, stats) for count, cold, stats in measure_no_hook(repo)]
    rows = baseline_rows + [row for row in payload["rows"] if row["manager"] != "no-hook"]
    payload["rows"] = rows
    payload_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    write_csv(rows)
    print("baseline-rows=3")
    return 0


def main():
    if "--baseline-only" in sys.argv:
        return run_baseline_only()
    repo = SCRATCH / "benchmark-node"
    prepare_repo(repo)
    write_manager_configs(repo)
    precommit = precommit_binary()
    rows = []
    for count, cold, stats in measure_no_hook(repo):
        rows.append(baseline_row(count, cold, stats))
    for manager in MANAGERS:
        configure_manager(repo, manager, precommit)
        for count in COUNTS:
            cold = timed_single_commit(repo, count)
            stats = run_hyperfine(repo, manager, count)
            rows.append(
                {
                    "manager": manager,
                    "files": count,
                    "coldSeconds": round(cold, 6),
                    "meanSeconds": stats["mean"],
                    "medianSeconds": stats["median"],
                    "stddevSeconds": stats.get("stddev"),
                    "minSeconds": stats["min"],
                    "maxSeconds": stats["max"],
                    "times": [round(value, 6) for value in stats.get("times", [])],
                    "runs": len(stats.get("times", [])),
                    "command": stats["command"],
                }
            )
            print(manager, count, round(stats["median"], 3))

    versions = node_versions()
    versions.update(
        {
            "simpleGitHooks": node_package_version(repo, "simple-git-hooks"),
            "lefthook": node_package_version(repo, "lefthook"),
            "preCommit": run([str(precommit), "--version"], repo)["stdout"].strip().replace("pre-commit ", ""),
            "hyperfine": run(["hyperfine", "--version"], repo)["stdout"].strip().replace("hyperfine ", ""),
        }
    )
    payload = {
        "methodology": {
            "measuredAt": measured_at(),
            "os": platform.platform(),
            "workload": "Warm git commit runs over a generated 50-file JavaScript fixture. Each run stages 1, 5, or 50 files whose only change is a numeric literal. The measured command is git commit; prepare/reset commands are excluded by hyperfine.",
            "runs": RUNS,
            "warmups": WARMUPS,
            "coldMeaning": "coldSeconds is one first observed commit for that manager/file-count before the hyperfine warmups. It is useful as a smoke observation only; it is not a cold-start distribution, and only the first count in a manager sequence follows installation.",
            "baseline": "no-hook rows run git -c core.hooksPath=../empty-hooks commit, so Git creates the commit without executing a pre-commit hook.",
            "equivalence": "All managers run eslint --fix followed by prettier --write over the same staged JavaScript files. The fixture is already formatted, so timing does not depend on autofix staging semantics. pre-commit uses local system hooks; lefthook uses serial jobs with stage_fixed enabled because both tasks write the same files. Manager configuration files are tracked in the baseline commit so reset commands cannot remove them.",
        },
        "versions": versions,
        "rows": rows,
    }
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "benchmark.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    write_csv(rows)
    print(f"rows={len(rows)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
