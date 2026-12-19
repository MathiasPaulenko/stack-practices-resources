#!/usr/bin/env python3
"""Run and capture a reproducible etcd minority-partition drill."""

from __future__ import annotations

import argparse
import csv
import shlex
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAB = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
COMPOSE_FILE = LAB / "docker-compose.yml"
NETWORK = "cap_etcdnet"
KEY = "cap-lab/register"
NODES = ["cap-etcd1", "cap-etcd2", "cap-etcd3"]
CLUSTER_ENDPOINTS = "http://etcd1:2379,http://etcd2:2379,http://etcd3:2379"
FIELDNAMES = [
    "experiment",
    "event",
    "elapsed_s",
    "actor",
    "operation",
    "consistency",
    "result",
    "value",
    "notes",
    "measured_at",
]


def run_command(args: list[str], input_text: str | None = None, timeout: int = 15) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        input=input_text,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def compose(*args: str, timeout: int = 30) -> subprocess.CompletedProcess[str]:
    return run_command(["docker", "compose", "-f", str(COMPOSE_FILE), *args], timeout=timeout)


def etcdctl(node: str, *args: str, command_timeout: str = "2s", timeout: int = 7) -> subprocess.CompletedProcess[str]:
    return run_command(
        ["docker", "exec", node, "etcdctl", f"--command-timeout={command_timeout}", *args],
        timeout=timeout,
    )


def parse_etcdctl_get(stdout: str, key: str) -> str | None:
    lines = [line.strip() for line in stdout.splitlines() if line.strip()]
    if len(lines) >= 2 and lines[0] == key:
        return lines[1]
    return None


def result_status(returncode: int, stdout: str, stderr: str) -> str:
    combined = f"{stdout}\n{stderr}".lower()
    if returncode == 0:
        return "success"
    if returncode == 124 or "deadline exceeded" in combined or "context deadline" in combined:
        return "timeout"
    return "error"


def compact_output(result: subprocess.CompletedProcess[str]) -> str:
    output = (result.stdout + result.stderr).strip()
    return output if output else "(no output)"


def wait_for_cluster(transcript: list[str]) -> None:
    deadline = time.monotonic() + 60
    last = None
    while time.monotonic() < deadline:
        last = etcdctl("cap-etcd1", f"--endpoints={CLUSTER_ENDPOINTS}", "endpoint", "health", timeout=5)
        if last.returncode == 0 and last.stdout.count("is healthy") == 3:
            transcript.append("cluster ready: 3 healthy endpoints")
            return
        time.sleep(1)
    raise RuntimeError(f"etcd cluster did not become healthy:\n{compact_output(last) if last else 'no probe'}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--keep-running", action="store_true", help="leave the cluster up after the drill")
    args = parser.parse_args()

    RESULTS.mkdir(exist_ok=True)
    transcript: list[str] = []
    events: list[dict[str, str]] = []

    def measured_at() -> str:
        return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")

    started_wall = measured_at()
    transcript.extend(
        [
            "CAP theorem evidence transcript: etcd partition",
            f"measuredAt: {started_wall}",
            "image: gcr.io/etcd-development/etcd:v3.5.16",
            "scope: local Docker evidence, not a production benchmark",
            "",
            "cluster reset: docker compose down -v --remove-orphans (lab containers only)",
        ]
    )

    compose("down", "-v", "--remove-orphans", timeout=30)
    up = compose("up", "-d", timeout=60)
    if up.returncode != 0:
        raise RuntimeError(compact_output(up))
    wait_for_cluster(transcript)

    zero = time.monotonic()

    def elapsed() -> str:
        return f"{time.monotonic() - zero:.2f}"

    def record(
        event: str,
        actor: str,
        operation: str,
        consistency: str,
        result: str,
        value: str = "",
        notes: str = "",
    ) -> None:
        events.append(
            {
                "experiment": "etcd",
                "event": event,
                "elapsed_s": elapsed(),
                "actor": actor,
                "operation": operation,
                "consistency": consistency,
                "result": result,
                "value": value,
                "notes": notes,
                "measured_at": measured_at(),
            }
        )

    def command_step(
        event: str,
        actor: str,
        operation: str,
        consistency: str,
        command: list[str],
        probe: subprocess.CompletedProcess[str] | None = None,
        value: str = "",
        notes: str = "",
    ) -> subprocess.CompletedProcess[str]:
        result = probe if probe is not None else run_command(command)
        status = result_status(result.returncode, result.stdout, result.stderr)
        record(event, actor, operation, consistency, status, value, notes)
        transcript.extend(
            [
                "",
                f"[{events[-1]['elapsed_s']}s] $ {shlex.join(command)}",
                f"exit={result.returncode} status={status}",
                compact_output(result),
            ]
        )
        if notes:
            transcript.append(f"note: {notes}")
        return result

    # Baseline before the cut.
    command_step(
        "baseline-write",
        "cap-etcd1",
        "write",
        "linearizable",
        ["docker", "exec", "cap-etcd1", "etcdctl", "put", KEY, "baseline-v1"],
        etcdctl("cap-etcd1", "put", KEY, "baseline-v1"),
        "baseline-v1",
        "written before the partition",
    )

    cut = run_command(["docker", "network", "disconnect", NETWORK, "cap-etcd3"])
    record("partition-start", "network", "disconnect", "n/a", result_status(cut.returncode, cut.stdout, cut.stderr), notes="cap-etcd3 isolated from cap_etcdnet")
    transcript.extend(["", f"[{events[-1]['elapsed_s']}s] $ docker network disconnect {NETWORK} cap-etcd3", f"exit={cut.returncode}", compact_output(cut)])

    time.sleep(1)
    command_step(
        "majority-write",
        "cap-etcd1",
        "write",
        "linearizable",
        ["docker", "exec", "cap-etcd1", "etcdctl", "put", KEY, "majority-v2"],
        etcdctl("cap-etcd1", "put", KEY, "majority-v2"),
        "majority-v2",
        "the two-node majority still has quorum",
    )

    isolated_read = etcdctl("cap-etcd3", "get", KEY)
    isolated_value = parse_etcdctl_get(isolated_read.stdout, KEY) or ""
    command_step(
        "minority-linearizable-read",
        "cap-etcd3",
        "read",
        "linearizable",
        ["docker", "exec", "cap-etcd3", "etcdctl", "--command-timeout=2s", "get", KEY],
        isolated_read,
        isolated_value,
        "a linearizable read cannot be served without quorum",
    )

    serializable_read = etcdctl("cap-etcd3", "get", KEY, "--consistency=s")
    stale_value = parse_etcdctl_get(serializable_read.stdout, KEY) or ""
    command_step(
        "minority-serializable-read",
        "cap-etcd3",
        "read",
        "serializable",
        ["docker", "exec", "cap-etcd3", "etcdctl", "--command-timeout=2s", "get", KEY, "--consistency=s"],
        serializable_read,
        stale_value,
        "the local member answers with pre-partition state",
    )

    isolated_write = etcdctl("cap-etcd3", "put", "cap-lab/isolated-write", "nope")
    command_step(
        "minority-write",
        "cap-etcd3",
        "write",
        "linearizable",
        ["docker", "exec", "cap-etcd3", "etcdctl", "--command-timeout=2s", "put", "cap-lab/isolated-write", "nope"],
        isolated_write,
        "",
        "writes require consensus, so the minority rejects work instead of diverging",
    )

    heal = run_command(["docker", "network", "connect", NETWORK, "cap-etcd3"])
    record("partition-heal", "network", "connect", "n/a", result_status(heal.returncode, heal.stdout, heal.stderr), notes="cap-etcd3 reconnected")
    transcript.extend(["", f"[{events[-1]['elapsed_s']}s] $ docker network connect {NETWORK} cap-etcd3", f"exit={heal.returncode}", compact_output(heal)])

    healed_read = None
    healed_value = ""
    for _ in range(20):
        healed_read = etcdctl("cap-etcd3", "get", KEY, "--consistency=s")
        healed_value = parse_etcdctl_get(healed_read.stdout, KEY) or ""
        if healed_value == "majority-v2":
            break
        time.sleep(0.5)
    command_step(
        "healed-serializable-read",
        "cap-etcd3",
        "read",
        "serializable",
        ["docker", "exec", "cap-etcd3", "etcdctl", "get", KEY, "--consistency=s"],
        healed_read,
        healed_value,
        "Raft catches the minority member up after the heal",
    )

    expectations = {
        "majority write succeeded": events[2]["result"] == "success" and events[2]["value"] == "majority-v2",
        "minority linearizable read failed": events[3]["result"] in {"timeout", "error"},
        "minority serializable read was stale": events[4]["result"] == "success" and events[4]["value"] == "baseline-v1",
        "minority write failed": events[5]["result"] in {"timeout", "error"},
        "healed read converged": events[-1]["result"] == "success" and events[-1]["value"] == "majority-v2",
    }
    passed = all(expectations.values())

    transcript.extend(["", "expectations:"])
    transcript.extend(f"- {name}: {'PASS' if ok else 'FAIL'}" for name, ok in expectations.items())
    transcript.append(f"overall: {'PASS' if passed else 'FAIL'}")

    datestamp = started_wall[:10].replace("-", "")
    transcript_path = RESULTS / f"etcd-partition-{datestamp}.txt"
    csv_path = RESULTS / "etcd-partition-events.csv"
    transcript_path.write_text("\n".join(transcript) + "\n", encoding="utf-8")
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(events)

    print(f"wrote {transcript_path}")
    print(f"wrote {csv_path}")
    print(f"overall: {'PASS' if passed else 'FAIL'}")

    if not args.keep_running:
        compose("down", "-v", "--remove-orphans", timeout=30)
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
