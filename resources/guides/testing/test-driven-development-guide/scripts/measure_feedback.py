"""Measure the local feedback time of the three companion test suites."""

from __future__ import annotations

import json
import os
import platform
import subprocess
import tempfile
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


def main() -> int:
    maven_cmd = os.environ.get("MAVEN_CMD", "mvn")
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
        rows.append(
            {
                "language": item["language"],
                "runner": item["runner"],
                "command": item["command"] if item["language"] != "Java" else "mvn -q test",
                **summarize(result),
            }
        )

    payload = {
        "artifact": "order-pricing-feedback-times",
        "methodology": {
            "date": "2026-12-16",
            "runs_per_suite": RUNS,
            "warmup_runs": WARMUP,
            "environment": {
                "os": f"{platform.system()} {platform.release()}",
                "python": platform.python_version(),
                "java": "OpenJDK 21.0.13.1",
                "maven": "Apache Maven 3.9.9",
                "node": "v26.13.1",
                "processor": "AMD Ryzen 9 9950X3D 16-Core Processor",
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
