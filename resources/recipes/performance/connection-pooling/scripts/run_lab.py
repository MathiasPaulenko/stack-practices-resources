"""Run the complete connection-pooling lab and regenerate measured evidence."""
import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RESOURCES = ["postgres", "mysql", "redis", "http"]
MODES = ["direct", "pooled"]
NETWORK = "connection-pooling-lab"


def run(command, cwd=ROOT, log_lines=None):
    printable = " ".join(str(part) for part in command).replace(RESULTS.as_posix(), "$PWD/results")
    print("$ " + printable, flush=True)
    completed = subprocess.run(command, cwd=cwd, text=True, capture_output=True)
    if log_lines is not None:
        log_lines.append("$ " + printable)
        output = (completed.stdout or "") + (completed.stderr or "")
        log_lines.extend(output.strip().splitlines())
        log_lines.append("")
    if completed.stdout:
        print(completed.stdout, end="")
    if completed.stderr:
        print(completed.stderr, end="", file=sys.stderr)
    if completed.returncode != 0:
        raise RuntimeError(f"command failed with exit code {completed.returncode}: {command}")
    return completed


def docker_client_args():
    return [
        "run",
        "--rm",
        "--network", NETWORK,
        "-v", f"{RESULTS.as_posix()}:/app/results",
        "-e", "PGHOST=postgres",
        "-e", "PGPORT=5432",
        "-e", "MYSQL_HOST=mysql",
        "-e", "MYSQL_PORT=3306",
        "-e", "REDIS_HOST=redis",
        "-e", "REDIS_PORT=6379",
        "-e", "HTTP_BASE_URL=http://http-target:8000",
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--operations", type=int, default=240)
    parser.add_argument("--concurrency", type=int, default=12)
    parser.add_argument("--keep-up", action="store_true")
    parser.add_argument("--skip-node", action="store_true")
    args = parser.parse_args()

    output_jsonl = RESULTS / "benchmark-results.jsonl"
    terminal_log = RESULTS / "benchmark-terminal.txt"
    RESULTS.mkdir(exist_ok=True)
    output_jsonl.unlink(missing_ok=True)
    terminal_log.unlink(missing_ok=True)

    log_lines = [
        f"connection pooling lab · operations={args.operations} concurrency={args.concurrency}",
        "clients and services run in the same Docker network; local-container evidence, not a universal benchmark",
        "",
    ]

    try:
        run(["docker", "compose", "down", "-v"], log_lines=None)
        run(["docker", "compose", "up", "-d", "--wait"], log_lines=None)
        run(["docker", "build", "-f", "Dockerfile.python", "-t", "connection-pooling-python-client", "."], log_lines=None)
        if not args.skip_node:
            run(["docker", "build", "-f", "Dockerfile.node", "-t", "connection-pooling-node-client", "."], log_lines=None)
        time.sleep(1)

        for resource in RESOURCES:
            for mode in MODES:
                run([
                    "docker",
                    *docker_client_args(),
                    "connection-pooling-python-client",
                    "python/bench_pool.py",
                    "--resource", resource,
                    "--mode", mode,
                    "--operations", str(args.operations),
                    "--concurrency", str(args.concurrency),
                    "--output", "/app/results/benchmark-results.jsonl",
                ], log_lines=log_lines)

        if not args.skip_node:
            for resource in RESOURCES:
                for mode in MODES:
                    run([
                        "docker",
                        *docker_client_args(),
                        "connection-pooling-node-client",
                        "src/bench_pool.js",
                        "--resource", resource,
                        "--mode", mode,
                        "--operations", str(args.operations),
                        "--concurrency", str(args.concurrency),
                        "--output", "/app/results/benchmark-results.jsonl",
                    ], log_lines=log_lines)

        run([
            "docker",
            *docker_client_args(),
            "connection-pooling-python-client",
            "python/exhaustion_demo.py",
            "--output", "/app/results/python-exhaustion.txt",
        ], log_lines=None)
        if not args.skip_node:
            run([
                "docker",
                *docker_client_args(),
                "connection-pooling-node-client",
                "src/exhaustion_demo.js",
            ], log_lines=None)

        terminal_log.write_text("\n".join(log_lines), encoding="utf-8")
        run([
            "docker",
            *docker_client_args(),
            "connection-pooling-python-client",
            "scripts/build-evidence.py",
        ], log_lines=None)
    finally:
        if not args.keep_up:
            subprocess.run(["docker", "compose", "down", "-v"], cwd=ROOT, check=False)


if __name__ == "__main__":
    main()
