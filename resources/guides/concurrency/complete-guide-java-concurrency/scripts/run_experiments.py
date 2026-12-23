#!/usr/bin/env python3
"""Run the Java concurrency laboratory and write the canonical artifacts.

The script compiles the harness once with the JDK 21 compiler and runs the same
bytecode on the configured JDKs. It refuses to overwrite artifacts unless
--force is passed, because the published guide quotes one concrete measurement
run rather than a moving mix of runs. Use --output-dir for a local reproduction
that leaves the canonical artifacts untouched.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import platform
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
ARTIFACTS = ROOT / "artifacts"
CLASSES = ROOT / ".build" / "classes"

DATA_FILES = [
    "io-results.csv",
    "pinning-results.csv",
    "backpressure-results.csv",
    "contention-results.csv",
    "timeout-events.csv",
    "cancellation-contrast-events.csv",
    "deadlock-thread-info.txt",
]


def binary(home: str | None, name: str) -> str:
    if home:
        suffix = ".exe" if os.name == "nt" else ""
        candidate = Path(home) / "bin" / f"{name}{suffix}"
        if candidate.exists():
            return str(candidate)
        raise SystemExit(f"{name} not found under {home}")
    found = shutil.which(name)
    if not found:
        raise SystemExit(f"{name} not found on PATH")
    return found


def run(command: list[str], timeout: int = 120) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        command,
        cwd=ROOT,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )
    if result.returncode != 0:
        sys.stderr.write(result.stdout)
        sys.stderr.write(result.stderr)
        raise SystemExit(f"command failed ({result.returncode}): {' '.join(command)}")
    return result


def java_version(java: str) -> str:
    result = run([java, "-version"], timeout=20)
    first_line = (result.stderr or result.stdout).splitlines()[0]
    return first_line.strip()


def machine_facts() -> tuple[str, float | None]:
    if os.name == "nt":
        command = [
            "powershell",
            "-NoProfile",
            "-Command",
            "(Get-CimInstance Win32_Processor | Select-Object -First 1 -ExpandProperty Name); (Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory",
        ]
        try:
            output = subprocess.check_output(command, text=True, timeout=20).splitlines()
            cpu = output[0].strip()
            memory_gib = round(int(output[1].strip()) / (1024**3), 1)
            return cpu, memory_gib
        except Exception:
            return platform.processor() or "unknown", None
    try:
        with open("/proc/cpuinfo", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("model name"):
                    cpu = line.split(":", 1)[1].strip()
                    break
            else:
                cpu = platform.processor() or "unknown"
        pages = os.sysconf("SC_PHYS_PAGES")
        page_size = os.sysconf("SC_PAGE_SIZE")
        return cpu, round(pages * page_size / (1024**3), 1)
    except Exception:
        return cpu if "cpu" in locals() else platform.processor() or "unknown", None


def parse_rows(output: str) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for raw in output.splitlines():
        line = raw.strip()
        if not line or "=" not in line:
            continue
        row: dict[str, str] = {}
        for part in line.split(","):
            key, sep, value = part.partition("=")
            if sep:
                row[key.strip()] = value.strip()
        if row:
            rows.append(row)
    return rows


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    if not rows:
        raise SystemExit(f"no rows to write in {path}")
    keys: list[str] = []
    for row in rows:
        for key in row:
            if key not in keys:
                keys.append(key)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=keys, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def compile_harness(javac: str) -> None:
    CLASSES.mkdir(parents=True, exist_ok=True)
    sources = sorted(str(path) for path in SRC.glob("*.java"))
    run([javac, "-encoding", "UTF-8", "-d", str(CLASSES), *sources], timeout=60)


def lab(java: str, experiment: str, *args: str, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    return run(
        [java, "-cp", str(CLASSES), "ConcurrencyLab", experiment, *args],
        timeout=timeout,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--jdk21-home", default=os.environ.get("JDK21_HOME"))
    parser.add_argument("--jdk25-home", default=os.environ.get("JDK25_HOME"))
    parser.add_argument("--force", action="store_true", help="replace existing measurement artifacts")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ARTIFACTS,
        help="directory for measurement artifacts (default: canonical artifacts/)",
    )
    args = parser.parse_args()

    output_dir = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    existing = [output_dir / name for name in DATA_FILES if (output_dir / name).exists()]
    if existing and not args.force:
        names = ", ".join(path.name for path in existing)
        print(f"measurement artifacts already exist in {output_dir} ({names}); pass --force to re-measure")
        return

    output_dir.mkdir(parents=True, exist_ok=True)
    javac21 = binary(args.jdk21_home, "javac")
    java21 = binary(args.jdk21_home, "java")
    java25 = binary(args.jdk25_home, "java")
    compile_harness(javac21)

    pinning_rows: list[dict[str, str]] = []
    for jdk_name, java in (("21", java21), ("25", java25)):
        for lock in ("synchronized", "reentrant"):
            output = lab(
                java,
                "pinning",
                "--lock", lock,
                "--tasks", "1200",
                "--shards", "128",
                "--delayMs", "50",
                "--rounds", "3",
                timeout=120,
            ).stdout
            for row in parse_rows(output):
                row["jdk"] = jdk_name
                pinning_rows.append(row)

    io_rows: list[dict[str, str]] = []
    scenarios = (
        ("fixed", "0"),
        ("virtual", "0"),
        ("fixed", "16"),
        ("virtual", "16"),
        ("virtualBounded", "16"),
    )
    for executor, server_limit in scenarios:
        output = lab(
            java25,
            "io",
            "--executor", executor,
            "--serverLimit", server_limit,
            "--tasks", "300",
            "--delayMs", "50",
            "--rounds", "3",
            timeout=120,
        ).stdout
        for row in parse_rows(output):
            row["jdk"] = "25"
            io_rows.append(row)

    backpressure_rows: list[dict[str, str]] = []
    for mode in ("unbounded", "bounded"):
        for repetition in range(1, 4):
            output = lab(
                java25,
                "backpressure",
                "--mode", mode,
                "--tasks", "300",
                "--delayMs", "40",
                "--core", "4",
                "--max", "8",
                "--queue", "32",
                "--payloadBytes", "4096",
                timeout=60,
            ).stdout
            for row in parse_rows(output):
                row["jdk"] = "25"
                row["repetition"] = str(repetition)
                backpressure_rows.append(row)

    contention_rows: list[dict[str, str]] = []
    for counter in ("synchronized", "atomic", "adder"):
        output = lab(
            java25,
            "contention",
            "--counter", counter,
            "--threads", "8",
            "--increments", "1000000",
            "--rounds", "5",
            timeout=60,
        ).stdout
        for row in parse_rows(output):
            row["jdk"] = "25"
            contention_rows.append(row)

    for rows, label in ((pinning_rows, "pinning"), (io_rows, "io")):
        bad = [row for row in rows if row.get("errors") not in (None, "0")]
        if bad:
            raise SystemExit(f"{label} measurement had client errors: {bad[0]}")

    timeout_output = lab(java25, "timeout", "--workMs", "500", "--timeoutMs", "100", timeout=20).stdout
    cancellation_output = lab(java25, "cancellation", "--workMs", "500", "--timeoutMs", "100", timeout=20).stdout
    deadlock_output = lab(java25, "deadlock", timeout=20).stdout

    write_csv(output_dir / "pinning-results.csv", pinning_rows)
    write_csv(output_dir / "io-results.csv", io_rows)
    write_csv(output_dir / "backpressure-results.csv", backpressure_rows)
    write_csv(output_dir / "contention-results.csv", contention_rows)
    (output_dir / "timeout-events.csv").write_text(
        "elapsed_ms,thread,event\n" + timeout_output.strip().replace("\r\n", "\n") + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (output_dir / "cancellation-contrast-events.csv").write_text(
        "scenario,elapsed_ms,thread,event\n" + cancellation_output.strip().replace("\r\n", "\n") + "\n",
        encoding="utf-8",
        newline="\n",
    )
    (output_dir / "deadlock-thread-info.txt").write_text(
        deadlock_output.strip().replace("\r\n", "\n") + "\n",
        encoding="utf-8",
        newline="\n",
    )

    methodology_path = output_dir / "methodology.json"
    measured_at = date.today().isoformat()
    if methodology_path.exists():
        try:
            measured_at = json.loads(methodology_path.read_text(encoding="utf-8"))["measuredAt"]
        except Exception:
            pass
    cpu_name, memory_gib = machine_facts()
    methodology = {
        "measuredAt": measured_at,
        "os": platform.platform(),
        "machine": {
            "cpu": cpu_name,
            "logicalProcessors": os.cpu_count(),
            "memoryGiB": memory_gib,
        },
        "jdk": {
            "21": java_version(java21),
            "25": java_version(java25),
        },
        "compiler": "same bytecode compiled with JDK 21 javac for both runtime measurements",
        "parameters": {
            "io": "300 tasks, 50 ms downstream delay, fixed pool 32, virtualBounded client limit 16, server worker pool 256, deterministic start stagger up to 32 ms to avoid a loopback listen-queue artifact, 3 rounds",
            "pinning": "1200 tasks, 128 independent shards, 50 ms socket delay, virtual threads, 3 rounds",
            "backpressure": "300 tasks, 40 ms task delay, core 4, max 8, queue 32, 4 KiB payload per queued task, 3 repetitions",
            "contention": "8 threads x 1000000 increments, 5 rounds after three full warm-up rounds",
            "cancellation": "500 ms worker, 100 ms orTimeout; contrast between timeout alone and an explicit cancellation token polled by the worker",
        },
        "caveats": [
            "localhost measurements isolate scheduler and executor behavior; they are not a prediction for a remote service",
            "the server uses a fixed platform-thread pool so it is not competing for the same virtual-thread carriers as the client",
            "this is a harness with explicit warm-up and repetitions, not a replacement for JMH microbenchmarks in every JIT-sensitive scenario",
        ],
    }
    methodology_path.write_text(json.dumps(methodology, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote artifacts in {output_dir}")


if __name__ == "__main__":
    main()
