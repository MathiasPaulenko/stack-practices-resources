"""Run the disposable PostgreSQL lab and all three language harnesses."""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULT_FILES = [
    "python.json",
    "python.txt",
    "node.json",
    "node.txt",
    "java.json",
    "java.txt",
    "cross-stack-results.json",
    "transcript.md",
]


def compose_env():
    env = os.environ.copy()
    env["COMPOSE_PROJECT_NAME"] = "sqlinjectionprevention"
    return env


def run(command):
    print("+ " + " ".join(command), flush=True)
    subprocess.run(command, cwd=ROOT, env=compose_env(), check=True)


def clear_stale_results():
    results_dir = ROOT / "results"
    results_dir.mkdir(exist_ok=True)
    for name in RESULT_FILES:
        path = results_dir / name
        if path.exists():
            path.unlink()


def main():
    clear_stale_results()
    try:
        run(["docker", "compose", "build"])
        run(["docker", "compose", "up", "-d", "db"])
        for service in ("python-runner", "node-runner", "java-runner"):
            run(["docker", "compose", "run", "--rm", service])
        run(["docker", "compose", "run", "--rm", "aggregator"])
    finally:
        subprocess.run(
            ["docker", "compose", "down", "--remove-orphans"],
            cwd=ROOT,
            env=compose_env(),
            check=False,
        )

    print("Harness finished: results/cross-stack-results.json and results/transcript.md")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        sys.exit(error.returncode)
