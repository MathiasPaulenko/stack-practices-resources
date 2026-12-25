"""Run the controlled pytest scaling benchmark and write stable JSON/CSV artifacts."""
from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import random
import shutil
import statistics
import subprocess
import sys
import time
from collections import defaultdict
from collections.abc import Iterable
from datetime import date
from pathlib import Path

from suite_lab.generate_suite import SHAPE_SPECS, generate_suite
from suite_lab.pytest_env import PLUGIN_ARGS, isolated_pytest_env

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"

SHAPE_ORDER = {name: index for index, name in enumerate(SHAPE_SPECS)}
CONFIGURATIONS = {
    "serial": [],
    "n2-load": ["-n", "2", "--dist=load"],
    "n4-load": ["-n", "4", "--dist=load"],
    "n4-loadscope": ["-n", "4", "--dist=loadscope"],
    "n4-loadfile": ["-n", "4", "--dist=loadfile"],
}
CONFIG_ORDER = {name: index for index, name in enumerate(CONFIGURATIONS)}

COVERAGE_MODES = {
    "off": {"args": [], "env": {}},
    "line": {"args": ["--cov=suitepkg", "--cov-report=term"], "env": {}},
    "branch": {"args": ["--cov=suitepkg", "--cov-branch", "--cov-report=term"], "env": {}},
    "sysmon-branch": {
        "args": ["--cov=suitepkg", "--cov-branch", "--cov-report=term"],
        "env": {"COVERAGE_CORE": "sysmon"},
    },
    "xdist-off": {
        "args": ["-n", "4", "--dist=load"],
        "env": {},
    },
    "xdist-line": {
        "args": ["--cov=suitepkg", "--cov-report=term", "-n", "4", "--dist=load"],
        "env": {},
    },
    "xdist-branch": {
        "args": ["--cov=suitepkg", "--cov-branch", "--cov-report=term", "-n", "4", "--dist=load"],
        "env": {},
    },
}


def shuffled_names(names: list[str], seed: str) -> list[str]:
    ordered = list(names)
    random.Random(seed).shuffle(ordered)
    return ordered



def write_json(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True) + "\n")


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def pytest_command(target: str, extra_args: list[str]) -> list[str]:
    return [
        sys.executable,
        "-m",
        "pytest",
        target,
        "-q",
        "-p",
        "no:cacheprovider",
        *PLUGIN_ARGS,
        "--tb=short",
        *extra_args,
    ]


def read_timing_events(timing_dir: Path) -> list[dict]:
    events: list[dict] = []
    if not timing_dir.exists():
        return events
    for path in sorted(timing_dir.glob("*.jsonl")):
        with path.open(encoding="utf-8") as handle:
            events.extend(json.loads(line) for line in handle if line.strip())
    return events


def run_timed_pytest(
    root: Path,
    target: str,
    extra_args: list[str],
    env_extra: dict[str, str] | None = None,
    timing_dir: Path | None = None,
) -> tuple[dict, list[dict]]:
    if timing_dir is not None:
        shutil.rmtree(timing_dir, ignore_errors=True)
        timing_dir.mkdir(parents=True, exist_ok=True)

    env = isolated_pytest_env()
    if timing_dir is not None:
        env["PYTEST_TIMING_DIR"] = str(timing_dir)
    if env_extra:
        env.update(env_extra)

    command = pytest_command(target, extra_args)
    started = time.perf_counter()
    completed = subprocess.run(
        command,
        cwd=root,
        env=env,
        text=True,
        capture_output=True,
        timeout=180,
        check=False,
    )
    wall_seconds = time.perf_counter() - started
    result = {
        "command": " ".join(command),
        "wall_seconds": round(wall_seconds, 4),
        "returncode": completed.returncode,
        "stdout_tail": completed.stdout[-1200:],
        "stderr_tail": completed.stderr[-1200:],
    }
    events = read_timing_events(timing_dir) if timing_dir is not None else []
    return result, events


def summarize_runs(runs: list[dict]) -> list[dict]:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for run in runs:
        if run.get("returncode") == 0:
            grouped[(run["shape"], run["configuration"])].append(run)

    rows: list[dict] = []
    for (shape, configuration), items in grouped.items():
        times = [float(item["wall_seconds"]) for item in items]
        rows.append(
            {
                "shape": shape,
                "configuration": configuration,
                "runs": len(times),
                "median_seconds": round(statistics.median(times), 4),
                "mean_seconds": round(statistics.mean(times), 4),
                "stdev_seconds": round(statistics.stdev(times), 4) if len(times) > 1 else 0.0,
                "min_seconds": round(min(times), 4),
                "max_seconds": round(max(times), 4),
            }
        )

    serial_medians = {
        row["shape"]: row["median_seconds"]
        for row in rows
        if row["configuration"] == "serial"
    }
    for row in rows:
        serial = serial_medians.get(row["shape"])
        row["speedup_vs_serial"] = round(serial / row["median_seconds"], 3) if serial else 1.0

    return sorted(
        rows,
        key=lambda row: (
            SHAPE_ORDER.get(row["shape"], 99),
            CONFIG_ORDER.get(row["configuration"], 99),
        ),
    )


def summarize_simple_runs(runs: list[dict], baseline_key: str, baseline_value: str, key_name: str) -> list[dict]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for run in runs:
        if run.get("returncode") == 0:
            grouped[run[key_name]].append(run)

    rows: list[dict] = []
    for key, items in grouped.items():
        times = [float(item["wall_seconds"]) for item in items]
        rows.append(
            {
                key_name: key,
                "runs": len(times),
                "median_seconds": round(statistics.median(times), 4),
                "mean_seconds": round(statistics.mean(times), 4),
                "stdev_seconds": round(statistics.stdev(times), 4) if len(times) > 1 else 0.0,
            }
        )
    baseline = next((row["median_seconds"] for row in rows if row[key_name] == baseline_value), None)
    for row in rows:
        row["cost_vs_off" if key_name == "mode" else "cost_vs_full"] = (
            round(row["median_seconds"] / baseline, 3) if baseline else 1.0
        )
    return rows


def measure_scaling(root: Path, repetitions: int) -> tuple[list[dict], list[dict], list[dict]]:
    runs: list[dict] = []
    timing_events: list[dict] = []
    scratch = root / ".bench-timing"
    for shape in SHAPE_SPECS:
        for repetition in range(repetitions):
            configurations = shuffled_names(list(CONFIGURATIONS), f"scaling-{shape}-{repetition}")
            for execution_order, configuration in enumerate(configurations):
                extra_args = CONFIGURATIONS[configuration]
                timing_dir = scratch / f"{shape}-{configuration}-{repetition}"
                result, events = run_timed_pytest(
                    root,
                    f"generated/{shape}",
                    extra_args,
                    timing_dir=timing_dir if repetition == 0 else None,
                )
                result.update(
                    {
                        "shape": shape,
                        "configuration": configuration,
                        "repetition": repetition,
                        "execution_order": execution_order,
                    }
                )
                runs.append(result)
                for event in events:
                    event.update({"shape": shape, "configuration": configuration, "repetition": repetition})
                    timing_events.append(event)
    shutil.rmtree(scratch, ignore_errors=True)
    summary = summarize_runs(runs)
    return runs, summary, timing_events


def summarize_coverage_runs(runs: list[dict]) -> list[dict]:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for run in runs:
        if run.get("returncode") == 0:
            grouped[(run["shape"], run["mode"])].append(run)

    rows: list[dict] = []
    for (shape, mode), items in grouped.items():
        times = [float(item["wall_seconds"]) for item in items]
        rows.append(
            {
                "shape": shape,
                "mode": mode,
                "runs": len(times),
                "median_seconds": round(statistics.median(times), 4),
                "mean_seconds": round(statistics.mean(times), 4),
                "stdev_seconds": round(statistics.stdev(times), 4) if len(times) > 1 else 0.0,
            }
        )
    baselines = {
        row["shape"]: row["median_seconds"]
        for row in rows
        if row["mode"] == "off"
    }
    mode_order = {name: index for index, name in enumerate(COVERAGE_MODES)}
    xdist_baselines = {
        row["shape"]: row["median_seconds"]
        for row in rows
        if row["mode"] == "xdist-off"
    }
    for row in rows:
        baseline = baselines.get(row["shape"])
        row["cost_vs_off"] = round(row["median_seconds"] / baseline, 3) if baseline else 1.0
        execution_baseline = xdist_baselines.get(row["shape"]) if row["mode"].startswith("xdist-") else baseline
        row["cost_vs_execution_baseline"] = (
            round(row["median_seconds"] / execution_baseline, 3) if execution_baseline else 1.0
        )
    return sorted(rows, key=lambda row: (SHAPE_ORDER.get(row["shape"], 99), mode_order.get(row["mode"], 99)))


def measure_coverage(root: Path, repetitions: int) -> tuple[list[dict], list[dict]]:
    runs: list[dict] = []
    for shape in ("unit", "io"):
        for repetition in range(repetitions):
            modes = shuffled_names(list(COVERAGE_MODES), f"coverage-{shape}-{repetition}")
            for execution_order, mode in enumerate(modes):
                spec = COVERAGE_MODES[mode]
                coverage_file = root / ".coverage-lab" / f"{shape}-{mode}-{repetition}"
                coverage_file.parent.mkdir(parents=True, exist_ok=True)
                for old_file in coverage_file.parent.glob(f"{shape}-{mode}-{repetition}*"):
                    old_file.unlink(missing_ok=True)
                env = dict(spec["env"])
                env["COVERAGE_FILE"] = str(coverage_file)
                result, _ = run_timed_pytest(
                    root,
                    f"generated/{shape}",
                    list(spec["args"]),
                    env_extra=env,
                )
                result.update({"shape": shape, "mode": mode, "repetition": repetition, "execution_order": execution_order})
                runs.append(result)
    shutil.rmtree(root / ".coverage-lab", ignore_errors=True)
    return runs, summarize_coverage_runs(runs)


def measure_markers(root: Path, repetitions: int) -> tuple[list[dict], list[dict]]:
    selections = {
        "full": [],
        "fast-only": ["-m", "fast"],
        "without-slow": ["-m", "not slow"],
        "fast-xdist": ["-m", "fast", "-n", "4", "--dist=load"],
    }
    runs: list[dict] = []
    for repetition in range(repetitions):
        ordered_selections = shuffled_names(list(selections), f"markers-{repetition}")
        for execution_order, selection in enumerate(ordered_selections):
            extra_args = selections[selection]
            result, _ = run_timed_pytest(root, "generated/io", extra_args)
            result.update({"selection": selection, "repetition": repetition, "execution_order": execution_order})
            runs.append(result)
    return runs, summarize_simple_runs(runs, "full", "full", "selection")


def measure_collection(root: Path, repetitions: int) -> tuple[list[dict], list[dict]]:
    runs: list[dict] = []
    for shape in SHAPE_SPECS:
        for repetition in range(repetitions):
            variants = {
                "normal": {},
                "heavy-import": {"PYTEST_LAB_HEAVY_IMPORT": "1"},
            }
            ordered_variants = shuffled_names(list(variants), f"collection-{shape}-{repetition}")
            for execution_order, variant in enumerate(ordered_variants):
                env = variants[variant]
                result, _ = run_timed_pytest(
                    root,
                    f"generated/{shape}",
                    ["--collect-only"],
                    env_extra=env,
                )
                result.update({"shape": shape, "variant": variant, "repetition": repetition, "execution_order": execution_order})
                runs.append(result)

    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for run in runs:
        if run["returncode"] == 0:
            grouped[(run["shape"], run["variant"])].append(run)
    rows: list[dict] = []
    for (shape, variant), items in grouped.items():
        times = [item["wall_seconds"] for item in items]
        rows.append(
            {
                "shape": shape,
                "variant": variant,
                "runs": len(times),
                "median_seconds": round(statistics.median(times), 4),
                "stdev_seconds": round(statistics.stdev(times), 4) if len(times) > 1 else 0.0,
                "test_count": SHAPE_SPECS[shape].test_count,
            }
        )
    return runs, rows


def package_version(package: str) -> str:
    result = subprocess.run(
        [sys.executable, "-m", "pip", "show", package],
        text=True,
        capture_output=True,
        check=False,
    )
    for line in result.stdout.splitlines():
        if line.startswith("Version:"):
            return line.split(":", 1)[1].strip()
    return "unknown"


def processor_name() -> str:
    if sys.platform.startswith("win"):
        try:
            import winreg

            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
            return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
        except OSError:
            pass
    elif sys.platform == "darwin":
        result = subprocess.run(["sysctl", "-n", "machdep.cpu.brand_string"], text=True, capture_output=True, check=False)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    else:
        cpuinfo = Path("/proc/cpuinfo")
        if cpuinfo.exists():
            for line in cpuinfo.read_text(encoding="utf-8", errors="ignore").splitlines():
                if line.startswith("model name"):
                    return line.split(":", 1)[1].strip()
    return platform.processor() or "unknown"


def write_methodology(root: Path, repetitions: int) -> dict:
    path = root / "data" / "methodology.json"
    existing = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    measured_at = existing.get("measuredAt", date.today().isoformat())
    payload = {
        "measuredAt": measured_at,
        "repetitions": repetitions,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "machine": platform.machine(),
        "processor": processor_name(),
        "logicalCpus": os.cpu_count(),
        "pytest": package_version("pytest"),
        "xdist": package_version("pytest-xdist"),
        "pytestCov": package_version("pytest-cov"),
        "coverage": package_version("coverage"),
        "repetitionsNote": "Median of repeated subprocess runs; configuration order is deterministically shuffled within each repetition, and timing events are kept for repetition 0 of each scaling cell.",
        "suiteManifest": "data/suite-manifest.json",
    }
    write_json(path, payload)
    return payload


def run_benchmark(root: Path = ROOT, repetitions: int = 3) -> dict[str, int]:
    generate_suite(root)
    data = root / "data"
    data.mkdir(exist_ok=True)

    for shape in SHAPE_SPECS:
        run_timed_pytest(root, f"generated/{shape}", ["--collect-only"])

    scaling_runs, scaling_summary, timing_events = measure_scaling(root, repetitions)
    coverage_runs, coverage_summary = measure_coverage(root, repetitions)
    marker_runs, marker_summary = measure_markers(root, repetitions)
    collection_runs, collection_summary = measure_collection(root, repetitions)

    write_jsonl(data / "benchmark-runs.jsonl", scaling_runs)
    write_json(data / "benchmark-summary.json", {"rows": scaling_summary})
    write_csv(
        data / "benchmark-summary.csv",
        scaling_summary,
        [
            "shape",
            "configuration",
            "runs",
            "median_seconds",
            "mean_seconds",
            "stdev_seconds",
            "min_seconds",
            "max_seconds",
            "speedup_vs_serial",
        ],
    )
    write_jsonl(data / "timing-events.jsonl", timing_events)
    write_jsonl(data / "coverage-runs.jsonl", coverage_runs)
    write_json(data / "coverage-summary.json", {"rows": coverage_summary})
    write_jsonl(data / "marker-runs.jsonl", marker_runs)
    write_json(data / "marker-summary.json", {"rows": marker_summary})
    write_jsonl(data / "collection-runs.jsonl", collection_runs)
    write_json(data / "collection-summary.json", {"rows": collection_summary})
    write_methodology(root, repetitions)

    failed = [run for run in scaling_runs + coverage_runs + marker_runs + collection_runs if run["returncode"] != 0]
    if failed:
        details = "\n".join(
            f"{run.get('shape', run.get('mode', run.get('selection', 'run')))} "
            f"{run.get('configuration', '')}: rc={run['returncode']} {run['stdout_tail'][-300:]}"
            for run in failed[:5]
        )
        raise RuntimeError(f"benchmark had {len(failed)} failing pytest runs\n{details}")

    return {
        "scaling_runs": len(scaling_runs),
        "coverage_runs": len(coverage_runs),
        "marker_runs": len(marker_runs),
        "collection_runs": len(collection_runs),
        "timing_events": len(timing_events),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repetitions", type=int, default=3)
    args = parser.parse_args()
    result = run_benchmark(repetitions=args.repetitions)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
