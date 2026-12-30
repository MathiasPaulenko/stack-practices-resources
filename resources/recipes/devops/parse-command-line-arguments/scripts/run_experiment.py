#!/usr/bin/env python3
"""Run the same CLI contract through argparse, Commander, and picocli."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
SCRATCH = ROOT / "scratch"
DASH_WORK = SCRATCH / "dash-work"

CASES = [
    {
        "id": "happy_convert",
        "argv": ["convert", "fixtures/sample.txt", "--output", "-", "--count", "2", "--uppercase", "--verbose"],
    },
    {
        "id": "stdin_stdout",
        "argv": ["convert", "-", "--output", "-", "--uppercase"],
        "stdin": "stdin payload\n",
    },
    {
        "id": "validate_ok",
        "argv": ["validate", "fixtures/sample.txt", "--strict"],
    },
    {
        "id": "strict_reject",
        "argv": ["validate", "fixtures/strict-bad.txt", "--strict"],
    },
    {
        "id": "invalid_count",
        "argv": ["convert", "fixtures/sample.txt", "--count", "nope"],
    },
    {
        "id": "zero_count",
        "argv": ["convert", "fixtures/sample.txt", "--count", "0"],
    },
    {
        "id": "unknown_option",
        "argv": ["convert", "fixtures/sample.txt", "--bogus"],
    },
    {
        "id": "missing_input",
        "argv": ["convert"],
    },
    {
        "id": "extra_operand",
        "argv": ["convert", "fixtures/sample.txt", "extra"],
    },
    {
        "id": "double_dash",
        "argv": ["convert", "--output", "-", "--", "--input.txt"],
        "cwd": "dash-work",
    },
    {
        "id": "missing_file",
        "argv": ["convert", "fixtures/missing.txt", "--output", "-"],
    },
    {
        "id": "root_help",
        "argv": ["--help"],
    },
    {
        "id": "convert_help",
        "argv": ["convert", "--help"],
    },
    {
        "id": "version",
        "argv": ["--version"],
    },
]

CONFIG_CASES = [
    {
        "id": "config_default",
        "argv": ["--config", "fixtures/missing.properties"],
    },
    {
        "id": "config_file",
        "argv": ["--config", "fixtures/filex.properties"],
    },
    {
        "id": "config_env",
        "argv": ["--config", "fixtures/filex.properties"],
        "env": {"FILEX_OUTPUT": "env-output.txt"},
    },
    {
        "id": "config_cli",
        "argv": ["--config", "fixtures/filex.properties", "--output", "cli-output.txt"],
        "env": {"FILEX_OUTPUT": "env-output.txt"},
    },
]


def run(
    command: list[str],
    cwd: Path,
    input_text: str | None = None,
    env_overrides: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[bytes]:
    env = os.environ.copy()
    env.pop("FILEX_OUTPUT", None)
    if env_overrides:
        env.update(env_overrides)
    return subprocess.run(
        command,
        cwd=cwd,
        env=env,
        input=input_text.encode("utf-8") if input_text is not None else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def npm_install() -> None:
    if (ROOT / "node_modules" / "commander").exists():
        return
    cache = SCRATCH / "npm-cache"
    cache.mkdir(parents=True, exist_ok=True)
    npm_executable = shutil.which("npm")
    if npm_executable is None:
        raise RuntimeError("npm is required to install the Commander dependency")
    command = [
        npm_executable,
        "ci",
        "--cache",
        str(cache),
        "--no-audit",
        "--no-fund",
    ]
    completed = subprocess.run(command, cwd=ROOT, check=False)
    if completed.returncode != 0:
        raise RuntimeError("npm ci failed; see the npm output above")


def maven_command() -> list[str]:
    args = [
        "-q",
        "-DskipTests",
        "compile",
        "dependency:copy-dependencies",
        "-DoutputDirectory=target/dependency",
    ]
    if shutil.which("mvn"):
        return ["mvn", *args]
    if shutil.which("docker"):
        cache = SCRATCH / "m2"
        cache.mkdir(parents=True, exist_ok=True)
        return [
            "docker",
            "run",
            "--rm",
            "-v",
            f"{ROOT}:/work",
            "-v",
            f"{cache}:/root/.m2",
            "-w",
            "/work",
            "maven:3.9.11-eclipse-temurin-21",
            "mvn",
            *args,
        ]
    raise RuntimeError("Java build needs either mvn or docker on PATH")


def build_java() -> None:
    jar = ROOT / "target" / "dependency" / "picocli-4.7.6.jar"
    classes = [
        ROOT / "target" / "classes" / "FilexCli.class",
        ROOT / "target" / "classes" / "FilexCli$ConvertCommand.class",
        ROOT / "target" / "classes" / "ConfigProbe.class",
    ]
    if jar.exists() and all(path.exists() for path in classes):
        return
    completed = subprocess.run(maven_command(), cwd=ROOT, check=False)
    if completed.returncode != 0:
        raise RuntimeError("Java build failed; see the Maven output above")


def java_classpath() -> str:
    separator = ";" if os.name == "nt" else ":"
    entries = [str(ROOT / "target" / "classes")]
    entries.extend(str(path) for path in sorted((ROOT / "target" / "dependency").glob("*.jar")))
    return separator.join(entries)


def runtime_commands() -> dict[str, dict[str, object]]:
    return {
        "python-argparse": {
            "label": "Python argparse",
            "command": [sys.executable, str(ROOT / "examples" / "filex_argparse.py")],
            "display": "python examples/filex_argparse.py",
            "probeCommand": [sys.executable, str(ROOT / "examples" / "config_probe_argparse.py")],
            "probeDisplay": "python examples/config_probe_argparse.py",
        },
        "node-commander": {
            "label": "Node.js Commander",
            "command": ["node", str(ROOT / "examples" / "filex_commander.js")],
            "display": "node examples/filex_commander.js",
            "probeCommand": ["node", str(ROOT / "examples" / "config_probe_commander.js")],
            "probeDisplay": "node examples/config_probe_commander.js",
        },
        "java-picocli": {
            "label": "Java picocli",
            "command": ["java", "-cp", java_classpath(), "FilexCli"],
            "display": "java -cp target/classes:target/dependency/picocli-4.7.6.jar FilexCli",
            "probeCommand": ["java", "-cp", java_classpath(), "ConfigProbe"],
            "probeDisplay": "java -cp target/classes:target/dependency/picocli-4.7.6.jar ConfigProbe",
        },
    }


def clean_output(data: bytes) -> str:
    return data.decode("utf-8", errors="replace").replace("\r\n", "\n")


def shell_join(parts: list[str]) -> str:
    rendered = []
    for part in parts:
        if any(char in part for char in " \t'\"$"):
            rendered.append("'" + part.replace("'", "'\\''") + "'")
        else:
            rendered.append(part)
    return " ".join(rendered)


def write_transcript(path: Path, display_command: str, exit_code: int, stdout: str, stderr: str) -> None:
    text = f"$ {display_command}\nexit={exit_code}\n--- stdout ---\n{stdout}--- stderr ---\n{stderr}"
    path.write_text(text, encoding="utf-8", newline="\n")


def main() -> int:
    RESULTS.mkdir(exist_ok=True)
    SCRATCH.mkdir(exist_ok=True)
    DASH_WORK.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / "fixtures" / "--input.txt", DASH_WORK / "--input.txt")

    npm_install()
    build_java()

    runs = []
    commands = runtime_commands()
    experiment_cases = [("cli-behavior", case) for case in CASES]
    experiment_cases.extend(("config-precedence", case) for case in CONFIG_CASES)
    for runtime_id, runtime in commands.items():
        for kind, case in experiment_cases:
            cwd = DASH_WORK if case.get("cwd") == "dash-work" else ROOT
            base_command = runtime["probeCommand"] if kind == "config-precedence" else runtime["command"]
            base_display = runtime["probeDisplay"] if kind == "config-precedence" else runtime["display"]
            command = [*base_command, *case["argv"]]
            completed = run(command, cwd, case.get("stdin"), case.get("env"))
            stdout = clean_output(completed.stdout)
            stderr = clean_output(completed.stderr)
            env_prefix = "".join(f"{key}={value} " for key, value in sorted(case.get("env", {}).items()))
            display_command = f"{env_prefix}{base_display} {shell_join(case['argv'])}"
            record = {
                "runtime": runtime_id,
                "runtimeLabel": runtime["label"],
                "kind": kind,
                "case": case["id"],
                "argv": case["argv"],
                "env": case.get("env", {}),
                "exitCode": completed.returncode,
                "stdout": stdout,
                "stderr": stderr,
                "transcript": f"results/{runtime_id}-{case['id']}.txt",
            }
            runs.append(record)
            write_transcript(
                ROOT / "results" / f"{runtime_id}-{case['id']}.txt",
                display_command,
                completed.returncode,
                stdout,
                stderr,
            )
            print(f"{runtime_id}/{case['id']}: exit={completed.returncode}")

    versions = {
        "python": subprocess.check_output([sys.executable, "--version"], text=True).strip(),
        "node": subprocess.check_output(["node", "--version"], text=True).strip(),
        "commander": json.loads((ROOT / "node_modules" / "commander" / "package.json").read_text())["version"],
        "java": subprocess.check_output(["java", "-version"], stderr=subprocess.STDOUT, text=True).splitlines()[0].strip(),
        "picocli": "4.7.6",
    }
    generated_at = datetime.now(UTC).isoformat()
    existing_runs = RESULTS / "runs.json"
    if existing_runs.exists():
        try:
            generated_at = json.loads(existing_runs.read_text(encoding="utf-8")).get("generatedAt", generated_at)
        except json.JSONDecodeError:
            pass
    payload = {
        "generatedAt": generated_at,
        "newlineNormalization": "CRLF was normalized to LF for storage; bytes are otherwise captured process output",
        "versions": versions,
        "runCount": len(runs),
        "runs": runs,
    }
    (RESULTS / "runs.json").write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote {len(runs)} runs to results/runs.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
