#!/usr/bin/env python3
"""Reproducible Redis production lab.

Runs the experiments behind the StackPractices guide and writes stable JSON/CSV
artifacts under results/. Requires Docker and Python packages from requirements.txt.
"""

import argparse
import csv
import hashlib
import json
import os
import random
import statistics
import subprocess
import sys
import threading
import time
from datetime import date
from pathlib import Path

import msgpack
import redis

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RAW = RESULTS / "raw"
TRANSCRIPTS = RESULTS / "transcripts"
RESULTS_JSON = RESULTS / "redis-production-measurements.json"
REDIS_IMAGE = "redis:8.2.0"
COMPOSE_FILE = ROOT / "docker-compose.yml"


def run(cmd, check=True, capture=True, cwd=None, env=None):
    proc = subprocess.run(
        [str(part) for part in cmd],
        cwd=cwd,
        env=env,
        text=True,
        stdout=subprocess.PIPE if capture else None,
        stderr=subprocess.PIPE if capture else None,
    )
    if check and proc.returncode != 0:
        details = ""
        if capture:
            details = f"\nstdout: {proc.stdout}\nstderr: {proc.stderr}"
        raise RuntimeError(f"command failed ({proc.returncode}): {' '.join(map(str, cmd))}{details}")
    return proc


def docker(*args, check=True):
    return run(["docker", *args], check=check)


def compose(*args, env=None, check=True):
    return run(["docker", "compose", "-f", COMPOSE_FILE, *args], check=check, cwd=ROOT, env=env)


def remove_container(name):
    docker("rm", "-f", name, check=False)


def wait_for_redis(port, timeout=15):
    deadline = time.time() + timeout
    last_error = None
    while time.time() < deadline:
        try:
            client = redis.Redis(host="127.0.0.1", port=port, socket_timeout=0.5, decode_responses=True)
            if client.ping():
                return client
        except Exception as exc:
            last_error = exc
        time.sleep(0.25)
    raise RuntimeError(f"Redis on port {port} did not become ready: {last_error}")


def start_redis(name, port, args="", restart_policy=None):
    remove_container(name)
    command = ["docker", "run", "-d", "--name", name, "-p", f"127.0.0.1:{port}:6379"]
    if restart_policy:
        command.extend(["--restart", restart_policy])
    command.extend([REDIS_IMAGE, "sh", "-c", f"exec redis-server {args}"])
    docker(*command[1:])
    return wait_for_redis(port)


def write_transcript(name, lines):
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
    path = TRANSCRIPTS / name
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")
    return path


def load_results():
    if RESULTS_JSON.exists():
        return json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    return {
        "methodology": {
            "measuredAt": date.today().isoformat(),
            "redisImage": REDIS_IMAGE,
            "environment": "Docker Desktop on Windows; values are reproducible orders of magnitude, not production SLOs",
            "probe": "custom timestamped Redis clients; failover probe runs inside the Docker network",
        },
        "experiments": {},
    }


def save_results(data):
    if RESULTS_JSON.exists():
        old = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
        old_date = old.get("methodology", {}).get("measuredAt")
        if old_date:
            data["methodology"]["measuredAt"] = old_date
    docker_version = docker("version", "--format", "{{.Server.Version}}", check=False).stdout.strip()
    if docker_version:
        data["methodology"]["dockerServerVersion"] = docker_version
    RESULTS.mkdir(parents=True, exist_ok=True)
    RESULTS_JSON.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def percentile(values, pct):
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    rank = (len(ordered) - 1) * pct / 100
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    fraction = rank - low
    return ordered[low] * (1 - fraction) + ordered[high] * fraction


def round_or_none(value, digits=3):
    return None if value is None else round(value, digits)


# ---------------------------------------------------------------------------
# Persistence drill


def write_jsonl(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True) + "\n")


def count_survivors(client, prefix, count):
    records = []
    missing = []
    for index in range(count):
        survived = client.get(f"{prefix}:{index}") is not None
        records.append({"writeIndex": index, "survived": survived})
        if not survived:
            missing.append(index)
    return sum(1 for record in records if record["survived"]), missing, records


def persistence_drill(repetitions=3, writes=100, interval=0.02):
    modes = {
        "none": '--save "" --appendonly no',
        "rdb": '--save "" --appendonly no',
        "aof": '--save "" --appendonly yes --appendfsync everysec',
        "rdb-aof": '--save "" --appendonly yes --appendfsync everysec',
    }
    rows = []
    transcript = ["# Persistence crash drill", "redis:8.2.0, kill -9 after 100 timed writes", "RDB arms snapshot synchronously after write 50; writes 0-49 are pre-snapshot", ""]
    port = 6390
    for mode, redis_args in modes.items():
        for repetition in range(1, repetitions + 1):
            name = f"redis-prod-persistence-{mode}-{repetition}"
            client = start_redis(name, port, redis_args)
            prefix = f"crash:{mode}:{repetition}"
            try:
                client.flushall()
                client.set("baseline", "1")
                snapshot_at = writes // 2
                for index in range(writes):
                    if mode in {"rdb", "rdb-aof"} and index == snapshot_at:
                        client.save()
                    client.set(f"{prefix}:{index}", str(index))
                    time.sleep(interval)
                docker("kill", name)
                docker("start", name)
                client = wait_for_redis(port)
                surviving, missing, survival_records = count_survivors(client, prefix, writes)
                raw_path = RAW / f"persistence-{mode}-run{repetition}.jsonl"
                write_jsonl(
                    raw_path,
                    [
                        {
                            **record,
                            "mode": mode,
                            "run": repetition,
                            "snapshotIndex": snapshot_at if mode in {"rdb", "rdb-aof"} else None,
                        }
                        for record in survival_records
                    ],
                )
                row = {
                    "mode": mode,
                    "run": repetition,
                    "writes": writes,
                    "survived": surviving,
                    "lost": writes - surviving,
                    "lossPct": round((writes - surviving) / writes * 100, 1),
                    "firstMissing": missing[0] if missing else None,
                    "rawLog": _display_path(raw_path),
                }
                rows.append(row)
                transcript.append(
                    f"{mode} run {repetition}: {surviving}/{writes} writes survived; "
                    f"lost={writes - surviving}; first_missing={row['firstMissing']}"
                )
            finally:
                remove_container(name)
    write_transcript("persistence-drill.txt", transcript)
    return rows


# ---------------------------------------------------------------------------
# Sentinel failover drill


def compose_env(down_after):
    env = os.environ.copy()
    env["DOWN_AFTER"] = str(down_after)
    return env


def parse_sentinel_replicas(output):
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    replicas = []
    current = {}
    for index in range(0, len(lines) - 1, 2):
        key, value = lines[index], lines[index + 1]
        if key == "name" and current:
            replicas.append(current)
            current = {}
        current[key] = value
    if current:
        replicas.append(current)
    return replicas


def sentinel_replicas_ready(output, minimum=2):
    replicas = parse_sentinel_replicas(output)
    ready = sum(
        1
        for replica in replicas
        if replica.get("master-link-status") == "ok" and "slave" in replica.get("flags", "").split(",")
    )
    return ready >= minimum


def wait_for_sentinel_replicas(timeout=30):
    deadline = time.time() + timeout
    sentinels = ("redis-prod-sentinel-1", "redis-prod-sentinel-2", "redis-prod-sentinel-3")
    while time.time() < deadline:
        ready_sentinels = 0
        for container in sentinels:
            proc = docker(
                "exec", container, "redis-cli", "-p", "26379",
                "SENTINEL", "replicas", "mymaster", check=False
            )
            if proc.returncode == 0 and sentinel_replicas_ready(proc.stdout):
                ready_sentinels += 1
        if ready_sentinels == len(sentinels):
            return
        time.sleep(0.5)
    raise RuntimeError("Sentinels did not all discover two synchronized replicas before the failover drill")


def wait_for_replication_catchup(timeout=30):
    deadline = time.time() + timeout
    replicas = ("redis-prod-replica-1", "redis-prod-replica-2")
    while time.time() < deadline:
        ready = 0
        for container in replicas:
            proc = docker("exec", container, "redis-cli", "INFO", "replication", check=False)
            link_ready = "master_link_status:up" in proc.stdout
            sync_finished = "master_sync_in_progress:0" in proc.stdout
            if proc.returncode == 0 and link_ready and sync_finished:
                ready += 1
        if ready == len(replicas):
            return
        time.sleep(0.5)
    raise RuntimeError("Replicas did not finish initial synchronization before the failover drill")


def _display_path(path):
    path = Path(path)
    try:
        return path.relative_to(ROOT).as_posix()
    except ValueError:
        return path.as_posix()


def analyze_failover_log(path, down_after, run_number):
    events = [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]
    sentinel_events = [event for event in events if event["kind"] == "sentinel"]
    direct_events = [event for event in events if event["kind"] == "direct"]
    first_ok_index = next((i for i, event in enumerate(sentinel_events) if event["outcome"] == "ok"), None)
    if first_ok_index is None:
        raise RuntimeError(f"probe never wrote successfully in {path}")
    first_bad_index = next(
        (i for i, event in enumerate(sentinel_events[first_ok_index + 1:], first_ok_index + 1) if event["outcome"] != "ok"),
        None,
    )
    if first_bad_index is None:
        raise RuntimeError(f"probe never observed a Sentinel write failure in {path}")
    first_recovery_index = next(
        (i for i, event in enumerate(sentinel_events[first_bad_index + 1:], first_bad_index + 1) if event["outcome"] == "ok"),
        None,
    )
    if first_recovery_index is None:
        raise RuntimeError(f"probe never recovered in {path}")
    first_bad = sentinel_events[first_bad_index]
    recovery = sentinel_events[first_recovery_index]
    failure_window = sentinel_events[first_bad_index:first_recovery_index]
    direct_after_failure = [event for event in direct_events if event["elapsedMs"] >= first_bad["elapsedMs"]]
    direct_failures = [event for event in direct_after_failure if event["outcome"] != "ok"]
    return {
        "downAfterMs": down_after,
        "run": run_number,
        "outageMs": recovery["elapsedMs"] - first_bad["elapsedMs"],
        "writesRejected": sum(1 for event in failure_window if event["outcome"] == "rejected"),
        "writesAmbiguous": sum(1 for event in failure_window if event["outcome"] == "ambiguous"),
        "writesInFailureWindow": len(failure_window),
        "firstFailureElapsedMs": first_bad["elapsedMs"],
        "recoveryElapsedMs": recovery["elapsedMs"],
        "promotedMaster": recovery["announcedMaster"],
        "directFailuresAfterKill": len(direct_failures),
        "directAttemptsAfterKill": len(direct_after_failure),
        "rawLog": _display_path(path),
    }


def failover_drill(repetitions=3):
    down_values = [1000, 5000, 10000]
    rows = []
    transcript = ["# Sentinel failover drill", "1 primary + 2 replicas + 3 sentinels; probe writes through Sentinel and to a fixed primary", ""]
    RAW.mkdir(parents=True, exist_ok=True)
    for down_after in down_values:
        for repetition in range(1, repetitions + 1):
            env = compose_env(down_after)
            compose("down", "-v", "--remove-orphans", env=env, check=False)
            compose("up", "-d", env=env)
            raw_path = RAW / f"failover-{down_after}-run{repetition}.jsonl"
            if raw_path.exists():
                raw_path.unlink()
            try:
                wait_for_sentinel_replicas()
                wait_for_replication_catchup()
                duration = down_after / 1000 + 8
                proc = subprocess.Popen(
                    [
                        "docker", "compose", "-f", str(COMPOSE_FILE), "exec", "-T", "probe",
                        "python", "scripts/sentinel_probe.py", "--duration", str(duration), "--output", raw_path.relative_to(ROOT).as_posix(),
                    ],
                    cwd=ROOT,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True,
                )
                time.sleep(2.5)
                compose("kill", "primary", env=env)
                stdout, stderr = proc.communicate(timeout=duration + 15)
                if proc.returncode != 0:
                    raise RuntimeError(f"sentinel probe failed\nstdout: {stdout}\nstderr: {stderr}")
                row = analyze_failover_log(raw_path, down_after, repetition)
                rows.append(row)
                transcript.append(
                    f"down-after {down_after}ms run {repetition}: outage={row['outageMs']}ms; "
                    f"rejected={row['writesRejected']}; ambiguous={row['writesAmbiguous']}; "
                    f"promoted={row['promotedMaster']}; fixed-client failures={row['directFailuresAfterKill']}/{row['directAttemptsAfterKill']}"
                )
            finally:
                compose("down", "-v", "--remove-orphans", env=env, check=False)
    write_transcript("sentinel-failover-drill.txt", transcript)
    return {"runs": rows, "rawLogs": sorted(path.relative_to(ROOT).as_posix() for path in RAW.glob("failover-*.jsonl"))}


# ---------------------------------------------------------------------------
# Memory serialization dataset


def make_object(shape, index):
    base = {
        "id": index,
        "username": f"user{index:05d}",
        "active": index % 3 != 0,
        "role": "reader" if index % 5 else "editor",
    }
    if shape == "small":
        return base
    base.update({
        "email": f"user{index:05d}@example.com",
        "plan": "team" if index % 4 else "free",
        "lastSeen": 1790000000 - index,
        "score": index % 1000,
    })
    if shape == "medium":
        return base
    base.update({
        "displayName": f"User Number {index:05d}",
        "timezone": "Europe/Madrid",
        "country": "ES",
        "bio": "x" * 180,
        "homepage": f"https://example.com/users/{index:05d}",
        "notificationEmail": True,
        "notificationPush": False,
        "loginCount": index % 250,
    })
    return base


def memory_serialization_drill(objects_per_run=1500):
    shapes = ["small", "medium", "large"]
    encodings = ["json", "msgpack", "hash"]
    rows = []
    name = "redis-prod-memory"
    port = 6391
    transcript = ["# Memory serialization drill", f"{objects_per_run} objects per arm; same logical object corpus", ""]
    for shape in shapes:
        objects = [make_object(shape, index) for index in range(objects_per_run)]
        canonical_json_bytes = sum(len(json.dumps(obj, separators=(",", ":")).encode()) for obj in objects) / objects_per_run
        for encoding in encodings:
            client = start_redis(name, port, '--save "" --appendonly no')
            try:
                baseline = client.info("memory")["used_memory"]
                pipe = client.pipeline(transaction=False)
                written = 0
                for index, obj in enumerate(objects):
                    key = f"obj:{shape}:{index}"
                    if encoding == "json":
                        pipe.set(key, json.dumps(obj, separators=(",", ":")))
                    elif encoding == "msgpack":
                        pipe.set(key, msgpack.packb(obj, use_bin_type=True))
                    else:
                        pipe.hset(key, mapping={field: str(value) for field, value in obj.items()})
                    written += 1
                    if written % 500 == 0:
                        pipe.execute()
                        pipe = client.pipeline(transaction=False)
                if written % 500:
                    pipe.execute()
                used = client.info("memory")["used_memory"]
                bytes_per_object = (used - baseline) / objects_per_run
                row = {
                    "shape": shape,
                    "encoding": encoding,
                    "objects": objects_per_run,
                    "canonicalJsonBytes": round(canonical_json_bytes, 2),
                    "usedMemoryBytes": used - baseline,
                    "bytesPerObject": round(bytes_per_object, 2),
                    "memoryOverheadVsJsonPayload": round(bytes_per_object / canonical_json_bytes, 2),
                }
                rows.append(row)
                transcript.append(
                    f"{shape}/{encoding}: {row['bytesPerObject']} bytes/object "
                    f"({row['memoryOverheadVsJsonPayload']}× canonical JSON payload)"
                )
            finally:
                remove_container(name)
    write_transcript("memory-serialization-drill.txt", transcript)
    return rows


# ---------------------------------------------------------------------------
# BGSAVE fork and write latency drill


def load_bgsave_dataset(client, target_mb):
    value = b"x" * 1024
    count = target_mb * 1024
    pipe = client.pipeline(transaction=False)
    for index in range(count):
        pipe.set(f"bgsave:{index}", value)
        if (index + 1) % 1000 == 0:
            pipe.execute()
            pipe = client.pipeline(transaction=False)
    if count % 1000:
        pipe.execute()
    return count


def latency_stats(events, start, end):
    values = [event["latencyMs"] for event in events if start <= event["mono"] < end]
    return {
        "samples": len(values),
        "p50Ms": round_or_none(percentile(values, 50)),
        "p99Ms": round_or_none(percentile(values, 99)),
        "maxMs": round_or_none(max(values) if values else None),
    }


def bgsave_drill(sizes_mb=(256, 768)):
    rows = []
    transcript = ["# BGSAVE fork and write-latency drill", "Individual SET probe while BGSAVE runs; Docker Desktop caveat applies", ""]
    port = 6392
    for target_mb in sizes_mb:
        name = f"redis-prod-bgsave-{target_mb}"
        client = start_redis(name, port, '--save "" --appendonly no')
        events = []
        try:
            count = load_bgsave_dataset(client, target_mb)
            used_before = client.info("memory")["used_memory"]
            stop = threading.Event()

            def writer():
                writer_client = redis.Redis(host="127.0.0.1", port=port, socket_timeout=1.0)
                value = b"y" * 1024
                index = 0
                while not stop.is_set():
                    key = f"bgsave:{index % count}"
                    started_mono = time.monotonic()
                    started_perf = time.perf_counter_ns()
                    try:
                        writer_client.set(key, value)
                        outcome = "ok"
                    except Exception:
                        outcome = "error"
                    latency_ms = (time.perf_counter_ns() - started_perf) / 1_000_000
                    events.append({"mono": started_mono, "latencyMs": latency_ms, "outcome": outcome})
                    index += 1

            thread = threading.Thread(target=writer, daemon=True)
            thread.start()
            time.sleep(1.0)
            trigger = time.monotonic()
            client.bgsave()
            in_progress = True
            fork_usec = None
            while in_progress:
                info = client.info("persistence")
                in_progress = bool(info.get("rdb_bgsave_in_progress"))
                time.sleep(0.05)
            persistence_info = client.info("persistence")
            stats_info = client.info("stats")
            fork_usec = stats_info.get("latest_fork_usec")
            cow_size = persistence_info.get("rdb_last_cow_size")
            finished = time.monotonic()
            time.sleep(0.7)
            stop.set()
            thread.join(timeout=3)
            before = latency_stats(events, trigger - 1.0, trigger)
            during = latency_stats(events, trigger, finished + 0.05)
            after = latency_stats(events, finished, finished + 0.7)
            row = {
                "targetPayloadMb": target_mb,
                "keys": count,
                "usedMemoryBytes": used_before,
                "forkUsec": fork_usec,
                "forkMs": round((fork_usec or 0) / 1000, 3),
                "rdbLastCowSizeBytes": cow_size,
                "bgsaveWindowMs": round((finished - trigger) * 1000, 1),
                "before": before,
                "during": during,
                "after": after,
                "writeErrors": sum(1 for event in events if event["outcome"] != "ok"),
            }
            rows.append(row)
            transcript.append(
                f"{target_mb}MB payload: fork={row['forkMs']}ms; bgsave_window={row['bgsaveWindowMs']}ms; "
                f"write p99 before/during={before['p99Ms']}/{during['p99Ms']}ms; max during={during['maxMs']}ms; cow={cow_size}B"
            )
        finally:
            remove_container(name)
    write_transcript("bgsave-drill.txt", transcript)
    return rows


# ---------------------------------------------------------------------------
# Eviction drill


def eviction_drill():
    policies = ["allkeys-lru", "allkeys-lfu", "noeviction"]
    rows = []
    transcript = ["# Eviction pressure drill", "12mb maxmemory, 12,000 attempted writes of 1KB values, canary key written before the fill", ""]
    port = 6393
    value = b"z" * 1024
    for policy in policies:
        name = f"redis-prod-eviction-{policy}"
        client = start_redis(name, port, f'--save "" --appendonly no --maxmemory 12mb --maxmemory-policy {policy}')
        try:
            client.set("canary", "important")
            if policy == "allkeys-lfu":
                for _ in range(200):
                    client.get("canary")
            written = 0
            write_errors = 0
            first_error = None
            attempts = 12000
            for index in range(attempts):
                try:
                    client.set(f"fill:{index}", value)
                    written += 1
                except redis.ResponseError as exc:
                    write_errors += 1
                    first_error = str(exc)
                    break
            stats = client.info("stats")
            row = {
                "policy": policy,
                "attempts": attempts,
                "writesAccepted": written,
                "writeErrors": write_errors,
                "firstError": first_error,
                "evictedKeys": stats.get("evicted_keys", 0),
                "canarySurvived": bool(client.exists("canary")),
                "usedMemoryBytes": client.info("memory")["used_memory"],
            }
            rows.append(row)
            transcript.append(
                f"{policy}: accepted={written}; evicted={row['evictedKeys']}; "
                f"canary={'survived' if row['canarySurvived'] else 'evicted'}; first_error={first_error or 'none'}"
            )
        finally:
            remove_container(name)
    write_transcript("eviction-drill.txt", transcript)
    return rows


# ---------------------------------------------------------------------------
# Backup restore drill


def dataset_checksum(client, count):
    digest = hashlib.sha256()
    for index in range(count):
        key = f"restore:{index}"
        value = client.get(key)
        if value is None:
            continue
        digest.update(key.encode() + b"\0" + str(value).encode() + b"\n")
    return digest.hexdigest()


def restore_drill(count=1000):
    transcript = ["# Restore drill", "BGSAVE on one container, restore dump.rdb into a clean container", ""]
    source_name = "redis-prod-restore-source"
    target_name = "redis-prod-restore-target"
    port = 6394
    backup_path = RAW / "restore-dump.rdb"
    RAW.mkdir(parents=True, exist_ok=True)
    client = start_redis(source_name, port, '--save "" --appendonly no')
    try:
        for index in range(count):
            client.set(f"restore:{index}", f"value-{index:04d}")
        source_checksum = dataset_checksum(client, count)
        source_dbsize = client.dbsize()
        client.bgsave()
        while client.info("persistence").get("rdb_bgsave_in_progress"):
            time.sleep(0.05)
        docker("cp", f"{source_name}:/data/dump.rdb", backup_path)
        backup_sha = hashlib.sha256(backup_path.read_bytes()).hexdigest()
    finally:
        remove_container(source_name)

    remove_container(target_name)
    docker(
        "create", "--name", target_name, "-p", "127.0.0.1:6394:6379", REDIS_IMAGE,
        "redis-server", "--save", "", "--appendonly", "no"
    )
    try:
        docker("cp", backup_path, f"{target_name}:/data/dump.rdb")
        docker("start", target_name)
        target = wait_for_redis(port)
        restored_checksum = dataset_checksum(target, count)
        row = {
            "objects": count,
            "sourceDbsize": source_dbsize,
            "restoredDbsize": target.dbsize(),
            "sourceChecksum": source_checksum,
            "restoredChecksum": restored_checksum,
            "checksumMatched": source_checksum == restored_checksum,
            "backupSha256": backup_sha,
        }
        transcript.append(
            f"source keys={source_dbsize}; restored keys={target.dbsize()}; checksum_match={row['checksumMatched']}"
        )
    finally:
        remove_container(target_name)
        if backup_path.exists():
            backup_path.unlink()
    write_transcript("restore-drill.txt", transcript)
    return row


# ---------------------------------------------------------------------------
# Summary CSV writers


def write_csv(path, rows, fieldnames):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow({key: row.get(key) for key in fieldnames})


def write_summary_csvs(data):
    experiments = data["experiments"]
    if "persistence" in experiments:
        write_csv(
            RESULTS / "persistence-crash-summary.csv",
            experiments["persistence"],
            ["mode", "run", "writes", "survived", "lost", "lossPct", "firstMissing", "rawLog"],
        )
    if "failover" in experiments:
        write_csv(
            RESULTS / "sentinel-failover-summary.csv",
            experiments["failover"]["runs"],
            ["downAfterMs", "run", "outageMs", "writesRejected", "writesAmbiguous", "writesInFailureWindow", "promotedMaster", "directFailuresAfterKill", "directAttemptsAfterKill", "rawLog"],
        )
    if "memorySerialization" in experiments:
        write_csv(
            RESULTS / "memory-serialization-summary.csv",
            experiments["memorySerialization"],
            ["shape", "encoding", "objects", "canonicalJsonBytes", "usedMemoryBytes", "bytesPerObject", "memoryOverheadVsJsonPayload"],
        )
    if "eviction" in experiments:
        write_csv(
            RESULTS / "eviction-pressure-summary.csv",
            experiments["eviction"],
            ["policy", "attempts", "writesAccepted", "writeErrors", "firstError", "evictedKeys", "canarySurvived", "usedMemoryBytes"],
        )
    if "bgsave" in experiments:
        flat = []
        for row in experiments["bgsave"]:
            flat.append({
                "targetPayloadMb": row["targetPayloadMb"],
                "keys": row["keys"],
                "usedMemoryBytes": row["usedMemoryBytes"],
                "forkMs": row["forkMs"],
                "bgsaveWindowMs": row["bgsaveWindowMs"],
                "rdbLastCowSizeBytes": row.get("rdbLastCowSizeBytes"),
                "writeP99BeforeMs": row["before"]["p99Ms"],
                "writeP99DuringMs": row["during"]["p99Ms"],
                "writeMaxDuringMs": row["during"]["maxMs"],
                "writeErrors": row["writeErrors"],
            })
        write_csv(
            RESULTS / "bgsave-fork-summary.csv",
            flat,
            ["targetPayloadMb", "keys", "usedMemoryBytes", "forkMs", "bgsaveWindowMs", "rdbLastCowSizeBytes", "writeP99BeforeMs", "writeP99DuringMs", "writeMaxDuringMs", "writeErrors"],
        )


def run_all(args):
    data = load_results()
    data["experiments"]["persistence"] = persistence_drill(repetitions=args.persistence_runs)
    print("persistence drill complete")
    data["experiments"]["failover"] = failover_drill(repetitions=args.failover_runs)
    print("failover drill complete")
    data["experiments"]["memorySerialization"] = memory_serialization_drill()
    print("memory serialization drill complete")
    data["experiments"]["bgsave"] = bgsave_drill()
    print("bgsave drill complete")
    data["experiments"]["eviction"] = eviction_drill()
    print("eviction drill complete")
    data["experiments"]["restore"] = restore_drill()
    print("restore drill complete")
    save_results(data)
    write_summary_csvs(data)
    print(f"wrote {RESULTS_JSON.relative_to(ROOT)}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["all", "persistence", "failover", "memory", "bgsave", "eviction", "restore"], nargs="?", default="all")
    parser.add_argument("--persistence-runs", type=int, default=3)
    parser.add_argument("--failover-runs", type=int, default=3)
    args = parser.parse_args()

    if args.command == "all":
        run_all(args)
        return

    data = load_results()
    if args.command == "persistence":
        data["experiments"]["persistence"] = persistence_drill(repetitions=args.persistence_runs)
    elif args.command == "failover":
        data["experiments"]["failover"] = failover_drill(repetitions=args.failover_runs)
    elif args.command == "memory":
        data["experiments"]["memorySerialization"] = memory_serialization_drill()
    elif args.command == "bgsave":
        data["experiments"]["bgsave"] = bgsave_drill()
    elif args.command == "eviction":
        data["experiments"]["eviction"] = eviction_drill()
    elif args.command == "restore":
        data["experiments"]["restore"] = restore_drill()
    save_results(data)
    write_summary_csvs(data)


if __name__ == "__main__":
    main()
