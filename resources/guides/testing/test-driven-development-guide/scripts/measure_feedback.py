"""Measure the local feedback time of the three companion test suites."""

from __future__ import annotations

import json
import os
import platform
import re
import subprocess
import tempfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RUNS = 15
WARMUP = 3


def hyperfine(command: str, cwd: Path, env_assignment: str | None = None) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tmp:
        output_path = Path(tmp.name)
    try:
        args = [
            "hyperfine",
            "--runs",
            str(RUNS),
            "--warmup",
            str(WARMUP),
            "--style",
            "none",
        ]
        if env_assignment:
            args.extend(["--env", env_assignment])
        args.extend(["--export-json", str(output_path), command])
        subprocess.run(
            args,
            cwd=cwd,
            check=True,
            text=True,
            capture_output=True,
        )
        payload = json.loads(output_path.read_text(encoding="utf-8"))
        return payload["results"][0]
    finally:
        output_path.unlink(missing_ok=True)


def summarize(result: dict) -> dict:
    wall_clock = result["summary"]["time_wall_clock"]
    return {
        "mean_seconds": round(wall_clock["mean"], 4),
        "stddev_seconds": round(wall_clock["stddev"], 4),
        "min_seconds": round(wall_clock["min"], 4),
        "max_seconds": round(wall_clock["max"], 4),
    }


def command_text(command: str) -> str:
    result = subprocess.run(command, shell=True, capture_output=True, text=True, timeout=20)
    return (result.stdout + result.stderr).strip()


def java_version() -> str:
    try:
        output = command_text("java -version")
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    version = re.search(r'version "([^"]+)"', output)
    if version and "OpenJDK" in output:
        return f"OpenJDK {version.group(1)}"
    if version:
        return version.group(1)
    return output.splitlines()[0] if output else "unknown"


def maven_version(maven_cmd: str) -> str:
    command = f'"{maven_cmd}" --version' if maven_cmd != "mvn" else "mvn --version"
    try:
        output = command_text(command)
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    version = re.search(r"Apache Maven ([^\s]+)", output)
    return f"Apache Maven {version.group(1)}" if version else "unknown"


def node_version() -> str:
    try:
        output = command_text("node --version")
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return output.splitlines()[0] if output else "unknown"


def processor_name() -> str:
    if platform.system() == "Windows":
        try:
            output = command_text(
                'powershell -NoProfile -Command "(Get-CimInstance Win32_Processor).Name"'
            )
            if output:
                return output.splitlines()[0].strip()
        except (OSError, subprocess.SubprocessError):
            pass
    if platform.system() == "Linux":
        cpuinfo = Path("/proc/cpuinfo")
        if cpuinfo.exists():
            match = re.search(
                r"^model name\s*:\s*(.+)$",
                cpuinfo.read_text(encoding="utf-8", errors="ignore"),
                re.M,
            )
            if match:
                return match.group(1).strip()
    return platform.processor() or platform.machine() or "unknown"


def main() -> int:
    maven_cmd = os.environ.get("MAVEN_CMD", "mvn")
    is_windows_custom_maven = (
        platform.system() == "Windows"
        and maven_cmd != "mvn"
        and not maven_cmd.lower().endswith((".cmd", ".bat", ".exe"))
    )
    if is_windows_custom_maven:
        cmd_candidate = Path(maven_cmd + ".cmd")
        if cmd_candidate.exists():
            maven_cmd = str(cmd_candidate)
    measurements = [
        {
            "language": "Python",
            "runner": "pytest 9.2.0",
            "command": "python -m pytest -q",
            "cwd": ROOT / "python",
            "env_assignment": "PYTEST_DISABLE_PLUGIN_AUTOLOAD=1",
        },
        {
            "language": "JavaScript",
            "runner": "Vitest 5.1.2",
            "command": "node node_modules/vitest/vitest.mjs run",
            "cwd": ROOT / "node",
        },
        {
            "language": "Java",
            "runner": "JUnit 6.1.3 via Maven Surefire 3.7.0",
            "command": f'"{maven_cmd}" -q test' if maven_cmd != "mvn" else "mvn -q test",
            "cwd": ROOT / "java",
        },
    ]

    rows = []
    for item in measurements:
        result = hyperfine(item["command"], item["cwd"], item.get("env_assignment"))
        row = {
            "language": item["language"],
            "runner": item["runner"],
            "command": item["command"] if item["language"] != "Java" else "mvn -q test",
            **summarize(result),
        }
        if item.get("env_assignment"):
            row["environment_variables"] = item["env_assignment"]
        rows.append(row)

    payload = {
        "artifact": "order-pricing-feedback-times",
        "methodology": {
            "date": date.today().isoformat(),
            "runs_per_suite": RUNS,
            "warmup_runs": WARMUP,
            "environment": {
                "os": f"{platform.system()} {platform.release()}",
                "python": platform.python_version(),
                "java": java_version(),
                "maven": maven_version(maven_cmd),
                "node": node_version(),
                "processor": processor_name(),
            },
            "meaning": "Wall-clock time of the complete local test command, including process and build-tool startup. It measures the feedback loop of this toy artifact on one machine; it is not a language benchmark.",
        },
        "results": rows,
    }
    DATA.mkdir(exist_ok=True)
    (DATA / "feedback-times.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    for row in rows:
        print(f"{row['language']}: {row['mean_seconds']:.3f}s mean")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
