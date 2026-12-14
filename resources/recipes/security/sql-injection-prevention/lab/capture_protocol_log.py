"""Capture the PostgreSQL statement-log evidence for parameter binding."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "results" / "postgres-protocol-log.txt"


def compose_env():
    env = os.environ.copy()
    env["COMPOSE_PROJECT_NAME"] = "sqlinjectionprevention"
    return env


def compose(*args):
    return ["docker", "compose", *args]


def run(command, capture_output=False):
    print("+ " + " ".join(command), flush=True)
    return subprocess.run(
        command,
        cwd=ROOT,
        env=compose_env(),
        check=True,
        text=True,
        capture_output=capture_output,
    )


def extract_probe_lines(logs):
    selected = []
    lines = logs.splitlines()
    for index, line in enumerate(lines):
        if "probe concatenated" not in line and "probe bound" not in line:
            continue
        selected.append(line)
        if "probe bound" not in line:
            continue
        for following in lines[index + 1 : index + 4]:
            if "parameters:" in following:
                selected.append(following)
                break
    return selected


def validate_excerpt(lines):
    concatenated = sum("probe concatenated" in line for line in lines)
    bound = sum("probe bound" in line for line in lines)
    parameters = sum("parameters:" in line for line in lines)
    if concatenated != 1 or bound != 1 or parameters != 1:
        raise SystemExit(
            "Could not isolate the expected protocol log lines "
            f"(concatenated={concatenated}, bound={bound}, parameters={parameters})"
        )


def main():
    try:
        run(compose("build", "python-runner"))
        run(compose("up", "-d", "db"))
        run(compose("run", "--rm", "python-runner", "python", "/app/protocol_probe.py"))
        completed = run(compose("logs", "--no-log-prefix", "db"), capture_output=True)
        excerpt = extract_probe_lines(completed.stdout)
        validate_excerpt(excerpt)
        OUTPUT.write_text("\n".join(excerpt) + "\n", encoding="utf-8")
        print("PASS protocol probe: results/postgres-protocol-log.txt")
    finally:
        subprocess.run(
            compose("down", "--remove-orphans"),
            cwd=ROOT,
            env=compose_env(),
            check=False,
        )


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
