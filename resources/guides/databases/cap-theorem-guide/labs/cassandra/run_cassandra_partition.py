#!/usr/bin/env python3
"""Run and capture a reproducible Cassandra partition/reconciliation drill."""

from __future__ import annotations

import argparse
import csv
import re
import shlex
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAB = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
COMPOSE_FILE = LAB / "docker-compose.yml"
SCHEMA_FILE = LAB / "schema.cql"
NETWORK = "cap_cassandranet"
KEY = "cap-partition-key"
QUORUM_KEY = "cap-quorum-probe"
NODES = ["cap-cassandra1", "cap-cassandra2", "cap-cassandra3"]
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


def run_command(args: list[str], input_text: str | None = None, timeout: int = 20) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args,
        input=input_text,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def compose(*args: str, timeout: int = 60) -> subprocess.CompletedProcess[str]:
    return run_command(["docker", "compose", "-f", str(COMPOSE_FILE), *args], timeout=timeout)


def with_consistency(consistency: str, statements: str) -> str:
    return f"CONSISTENCY {consistency};\n{statements.strip()}\n"


def cql(node: str, consistency: str, statements: str, timeout: int = 20) -> subprocess.CompletedProcess[str]:
    return run_command(
        ["docker", "exec", "-i", node, "cqlsh"],
        input_text=with_consistency(consistency, statements),
        timeout=timeout,
    )


def parse_cqlsh_single_value(stdout: str) -> str | None:
    lines = stdout.splitlines()
    separator_seen = False
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if re.fullmatch(r"[-+\s]+", stripped) and "-" in stripped:
            separator_seen = True
            continue
        if separator_seen and stripped.startswith("("):
            return None
        if separator_seen and "|" in line:
            parts = [part.strip() for part in line.split("|")]
            if len(parts) >= 2 and parts[1]:
                return parts[1]
            if parts and parts[0]:
                return parts[0]
        if separator_seen:
            return stripped
    return None


def result_status(returncode: int, stdout: str, stderr: str) -> str:
    combined = f"{stdout}\n{stderr}".lower()
    if "unavailable" in combined or "no host available" in combined or "cannot achieve" in combined:
        return "unavailable"
    if "timed out" in combined or "timeout" in combined:
        return "timeout"
    if returncode == 0:
        return "success"
    return "error"


def compact_output(result: subprocess.CompletedProcess[str]) -> str:
    output = (result.stdout + result.stderr).strip()
    return output if output else "(no output)"


def status_state_counts(nodetool_status: str) -> dict[str, int]:
    return {
        state: len(re.findall(rf"^{state}\s", nodetool_status, flags=re.MULTILINE))
        for state in ["UN", "DN"]
    }


def wait_for_cqlsh(node: str, timeout_seconds: int = 180) -> None:
    deadline = time.monotonic() + timeout_seconds
    last = None
    while time.monotonic() < deadline:
        last = cql(node, "ONE", "SELECT release_version FROM system.local;", timeout=10)
        if last.returncode == 0 and "release_version" in last.stdout:
            return
        time.sleep(3)
    raise RuntimeError(f"{node} did not accept CQL:\n{compact_output(last) if last else 'no probe'}")


def wait_for_cluster(transcript: list[str]) -> None:
    for node in NODES:
        wait_for_cqlsh(node)
    deadline = time.monotonic() + 180
    last = None
    while time.monotonic() < deadline:
        last = run_command(["docker", "exec", "cap-cassandra1", "nodetool", "status"], timeout=15)
        up_normal = len(re.findall(r"^UN\s", last.stdout, flags=re.MULTILINE))
        if last.returncode == 0 and up_normal == 3:
            transcript.append("cluster ready: 3 nodes UN in nodetool status")
            return
        time.sleep(3)
    raise RuntimeError(f"Cassandra cluster did not reach UN/UN/UN:\n{compact_output(last) if last else 'no probe'}")


def wait_for_partition_detection(node: str, transcript: list[str], timeout_seconds: int = 75) -> None:
    deadline = time.monotonic() + timeout_seconds
    last = None
    while time.monotonic() < deadline:
        last = run_command(["docker", "exec", node, "nodetool", "status"], timeout=15)
        states = status_state_counts(last.stdout)
        if last.returncode == 0 and states["DN"] >= 2:
            transcript.append(f"partition detected on {node}: {states['DN']} peers marked DN")
            return
        time.sleep(1)
    raise RuntimeError(f"{node} did not mark both peers down after the network cut:\n{compact_output(last) if last else 'no probe'}")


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
            "CAP theorem evidence transcript: Cassandra partition",
            f"measuredAt: {started_wall}",
            "image: cassandra:5.0.3",
            "schema: SimpleStrategy RF=3 on three local Docker nodes",
            "scope: local Docker evidence, not a production benchmark",
            "note: explicit write timestamps make the last-write-wins outcome inspectable; they are harness controls, not an application recommendation",
            "",
            "cluster reset: docker compose down -v --remove-orphans (lab containers only)",
        ]
    )

    compose("down", "-v", "--remove-orphans", timeout=60)
    up = compose("up", "-d", timeout=420)
    if up.returncode != 0:
        raise RuntimeError(compact_output(up))
    wait_for_cluster(transcript)

    schema = cql("cap-cassandra1", "ONE", SCHEMA_FILE.read_text(encoding="utf-8"), timeout=30)
    if schema.returncode != 0:
        raise RuntimeError(f"schema failed:\n{compact_output(schema)}")
    truncate = cql("cap-cassandra1", "ONE", "TRUNCATE caplab.partition_register;", timeout=30)
    transcript.extend(["", "schema applied and partition_register truncated", compact_output(truncate)])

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
                "experiment": "cassandra",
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
        description: str,
        result: subprocess.CompletedProcess[str],
        value: str = "",
        notes: str = "",
    ) -> subprocess.CompletedProcess[str]:
        status = result_status(result.returncode, result.stdout, result.stderr)
        record(event, actor, operation, consistency, status, value, notes)
        transcript.extend(
            [
                "",
                f"[{events[-1]['elapsed_s']}s] {description}",
                f"exit={result.returncode} status={status}",
                compact_output(result),
            ]
        )
        if notes:
            transcript.append(f"note: {notes}")
        return result

    cut = run_command(["docker", "network", "disconnect", NETWORK, "cap-cassandra3"])
    record("partition-start", "network", "disconnect", "n/a", result_status(cut.returncode, cut.stdout, cut.stderr), notes="cap-cassandra3 isolated from cap_cassandranet")
    transcript.extend(["", f"[{events[-1]['elapsed_s']}s] $ docker network disconnect {NETWORK} cap-cassandra3", f"exit={cut.returncode}", compact_output(cut)])

    wait_for_partition_detection("cap-cassandra3", transcript)
    majority_ts = int(time.time() * 1_000_000)
    majority_write = cql(
        "cap-cassandra1",
        "ONE",
        f"INSERT INTO caplab.partition_register (id, value) VALUES ('{KEY}', 'majority-write') USING TIMESTAMP {majority_ts};",
    )
    command_step(
        "majority-one-write",
        "cap-cassandra1",
        "write",
        "ONE",
        "CONSISTENCY ONE; write majority-write through cap-cassandra1",
        majority_write,
        "majority-write",
        "accepted at consistency level ONE even though cap-cassandra3 cannot be reached",
    )

    time.sleep(1.2)
    minority_ts = int(time.time() * 1_000_000)
    minority_write = cql(
        "cap-cassandra3",
        "ONE",
        f"INSERT INTO caplab.partition_register (id, value) VALUES ('{KEY}', 'minority-write') USING TIMESTAMP {minority_ts};",
    )
    command_step(
        "minority-one-write",
        "cap-cassandra3",
        "write",
        "ONE",
        "CONSISTENCY ONE; write minority-write through cap-cassandra3",
        minority_write,
        "minority-write",
        "also accepted: availability on both sides creates divergence",
    )

    majority_read = cql("cap-cassandra1", "ONE", f"SELECT value FROM caplab.partition_register WHERE id='{KEY}';")
    majority_value = parse_cqlsh_single_value(majority_read.stdout) or ""
    command_step(
        "majority-one-read",
        "cap-cassandra1",
        "read",
        "ONE",
        "CONSISTENCY ONE; read through cap-cassandra1",
        majority_read,
        majority_value,
        "the majority side sees its own acknowledged write",
    )

    minority_read = cql("cap-cassandra3", "ONE", f"SELECT value FROM caplab.partition_register WHERE id='{KEY}';")
    minority_value = parse_cqlsh_single_value(minority_read.stdout) or ""
    command_step(
        "minority-one-read",
        "cap-cassandra3",
        "read",
        "ONE",
        "CONSISTENCY ONE; read through cap-cassandra3",
        minority_read,
        minority_value,
        "the isolated side sees a different acknowledged write",
    )

    minority_quorum = cql(
        "cap-cassandra3",
        "QUORUM",
        f"INSERT INTO caplab.partition_register (id, value) VALUES ('{QUORUM_KEY}', 'minority-quorum-attempt') USING TIMESTAMP {int(time.time() * 1_000_000)};",
    )
    command_step(
        "minority-quorum-write",
        "cap-cassandra3",
        "write",
        "QUORUM",
        "CONSISTENCY QUORUM; write through cap-cassandra3",
        minority_quorum,
        "",
        "QUORUM needs two of three replicas, so the isolated side cannot confirm it; the probe uses a separate key because a timed-out write can still land on a replica",
    )

    majority_quorum_read = cql("cap-cassandra1", "QUORUM", f"SELECT value FROM caplab.partition_register WHERE id='{KEY}';")
    majority_quorum_value = parse_cqlsh_single_value(majority_quorum_read.stdout) or ""
    command_step(
        "majority-quorum-read",
        "cap-cassandra1",
        "read",
        "QUORUM",
        "CONSISTENCY QUORUM; read through cap-cassandra1",
        majority_quorum_read,
        majority_quorum_value,
        "the two-node side can intersect replicas and serve quorum reads",
    )

    heal = run_command(["docker", "network", "connect", NETWORK, "cap-cassandra3"])
    record("partition-heal", "network", "connect", "n/a", result_status(heal.returncode, heal.stdout, heal.stderr), notes="cap-cassandra3 reconnected")
    transcript.extend(["", f"[{events[-1]['elapsed_s']}s] $ docker network connect {NETWORK} cap-cassandra3", f"exit={heal.returncode}", compact_output(heal)])

    time.sleep(3)
    post_heal_majority = cql("cap-cassandra1", "ONE", f"SELECT value FROM caplab.partition_register WHERE id='{KEY}';")
    post_heal_majority_value = parse_cqlsh_single_value(post_heal_majority.stdout) or ""
    command_step(
        "post-heal-majority-read",
        "cap-cassandra1",
        "read",
        "ONE",
        "post-heal CONSISTENCY ONE read through cap-cassandra1",
        post_heal_majority,
        post_heal_majority_value,
        "reconnecting the network does not by itself decide which write survives",
    )

    post_heal_minority = cql("cap-cassandra3", "ONE", f"SELECT value FROM caplab.partition_register WHERE id='{KEY}';")
    post_heal_minority_value = parse_cqlsh_single_value(post_heal_minority.stdout) or ""
    command_step(
        "post-heal-minority-read",
        "cap-cassandra3",
        "read",
        "ONE",
        "post-heal CONSISTENCY ONE read through cap-cassandra3",
        post_heal_minority,
        post_heal_minority_value,
        "consistency level ONE does not pin the answering replica; divergence can persist until anti-entropy or repair reconciles replicas",
    )

    repair = run_command(["docker", "exec", "cap-cassandra1", "nodetool", "repair", "caplab"], timeout=420)
    command_step(
        "nodetool-repair",
        "cap-cassandra1",
        "repair",
        "anti-entropy",
        "$ docker exec cap-cassandra1 nodetool repair caplab",
        repair,
        "",
        "anti-entropy repair exchanges the divergent replicas; Cassandra then applies last-write-wins by timestamp",
    )

    final_reads: list[tuple[str, str]] = []
    converged_value = ""
    for node in ["cap-cassandra1", "cap-cassandra3"]:
        final = cql(node, "ONE", f"SELECT value FROM caplab.partition_register WHERE id='{KEY}';")
        final_value = parse_cqlsh_single_value(final.stdout) or ""
        final_reads.append((node, final_value))
        converged_value = final_value or converged_value
        command_step(
            f"final-{node}-read",
            node,
            "read",
            "ONE",
            f"post-repair CONSISTENCY ONE read through {node}",
            final,
            final_value,
            "after repair both sides should resolve to the write with the later timestamp",
        )

    events_by_name = {event["event"]: event for event in events}
    expectations = {
        "both ONE writes were accepted": events_by_name["majority-one-write"]["result"] == "success" and events_by_name["minority-one-write"]["result"] == "success",
        "partition reads diverged": events_by_name["majority-one-read"]["value"] == "majority-write" and events_by_name["minority-one-read"]["value"] == "minority-write",
        "minority QUORUM write failed": events_by_name["minority-quorum-write"]["result"] in {"timeout", "unavailable", "error"},
        "majority QUORUM read succeeded": events_by_name["majority-quorum-read"]["result"] == "success" and events_by_name["majority-quorum-read"]["value"] == "majority-write",
        "repair converged replicas": len(set(value for _, value in final_reads)) == 1 and final_reads[0][1] == "minority-write",
    }
    passed = all(expectations.values())

    transcript.extend(["", "expectations:"])
    transcript.extend(f"- {name}: {'PASS' if ok else 'FAIL'}" for name, ok in expectations.items())
    transcript.append(f"overall: {'PASS' if passed else 'FAIL'}")

    datestamp = started_wall[:10].replace("-", "")
    transcript_path = RESULTS / f"cassandra-partition-{datestamp}.txt"
    csv_path = RESULTS / "cassandra-partition-events.csv"
    transcript_path.write_text("\n".join(transcript) + "\n", encoding="utf-8")
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(events)

    print(f"wrote {transcript_path}")
    print(f"wrote {csv_path}")
    print(f"overall: {'PASS' if passed else 'FAIL'}")

    if not args.keep_running:
        compose("down", "-v", "--remove-orphans", timeout=60)
    return 0 if passed else 2


if __name__ == "__main__":
    raise SystemExit(main())
