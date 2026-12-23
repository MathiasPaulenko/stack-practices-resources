#!/usr/bin/env python3
"""Reproducible Kafka production lab.

Runs the measured drills behind the StackPractices Kafka production guide and
writes stable JSON/CSV artifacts under results/. Requires Docker and the Python
packages from requirements.txt.
"""

import argparse
import csv
import json
import re
import statistics
import subprocess
import sys
import threading
import time
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from confluent_kafka import KafkaException, Producer

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
RAW = RESULTS / "raw"
TRANSCRIPTS = RESULTS / "transcripts"
RESULTS_JSON = RESULTS / "kafka-production-measurements.json"
KAFKA_IMAGE = "apache/kafka:4.4.0"
COMPOSE_PROJECT = "kafka-prod-lab"
BOOTSTRAP_HOST = "localhost:29092,localhost:29093,localhost:29094"
BOOTSTRAP_INTERNAL = "kafka1:9092,kafka2:9092,kafka3:9092"
BROKERS = {1: "kafka-prod-lab-1", 2: "kafka-prod-lab-2", 3: "kafka-prod-lab-3"}
KAFKA_BIN = "/opt/kafka/bin"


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


def compose(*args, check=True):
    return run(
        ["docker", "compose", "-p", COMPOSE_PROJECT, "-f", ROOT / "docker-compose.yml", *args],
        check=check,
        cwd=ROOT,
    )


def kafka_exec(script, *args, broker=1, check=True):
    return docker(
        "exec",
        BROKERS[broker],
        f"{KAFKA_BIN}/{script}",
        *args,
        check=check,
    )


def cluster_up(clean=False):
    if clean:
        compose("down", "-v", "--remove-orphans", check=False)
    compose("up", "-d")
    wait_for_cluster()


def cluster_down():
    compose("down", check=False)


def wait_for_cluster(timeout=45):
    deadline = time.time() + timeout
    last_error = None
    while time.time() < deadline:
        proc = kafka_exec(
            "kafka-topics.sh",
            "--list",
            "--bootstrap-server",
            BOOTSTRAP_INTERNAL,
            check=False,
        )
        if proc.returncode == 0:
            return
        last_error = (proc.stderr or proc.stdout).strip()
        time.sleep(1)
    raise RuntimeError(f"Kafka cluster did not become ready: {last_error}")


def running_broker():
    for broker in sorted(BROKERS):
        proc = docker("inspect", "-f", "{{.State.Running}}", BROKERS[broker], check=False)
        if proc.returncode == 0 and proc.stdout.strip() == "true":
            return broker
    raise RuntimeError("no Kafka broker containers are running")


def create_topic(topic, partitions=12, replication_factor=3, configs=None, replica_assignment=None):
    delete_topic(topic)
    args = [
        "--create",
        "--bootstrap-server",
        BOOTSTRAP_INTERNAL,
        "--topic",
        topic,
    ]
    if replica_assignment:
        args.extend(["--replica-assignment", replica_assignment])
    else:
        args.extend(["--partitions", str(partitions), "--replication-factor", str(replication_factor)])
    for key, value in (configs or {}).items():
        args.extend(["--config", f"{key}={value}"])
    proc = kafka_exec("kafka-topics.sh", *args, check=False)
    if proc.returncode != 0 and "already exists" not in proc.stderr:
        raise RuntimeError(f"could not create topic {topic}: {proc.stderr or proc.stdout}")
    wait_for_isr(topic, partitions)


def topic_exists(topic):
    proc = kafka_exec(
        "kafka-topics.sh",
        "--list",
        "--bootstrap-server",
        BOOTSTRAP_INTERNAL,
        check=False,
    )
    return topic in {line.strip() for line in proc.stdout.splitlines()}


def delete_topic(topic):
    if not topic_exists(topic):
        return
    kafka_exec(
        "kafka-topics.sh",
        "--delete",
        "--bootstrap-server",
        BOOTSTRAP_INTERNAL,
        "--topic",
        topic,
        check=False,
    )
    deadline = time.time() + 20
    while time.time() < deadline:
        if not topic_exists(topic):
            return
        time.sleep(0.5)


def describe_topic(topic, broker=1):
    proc = kafka_exec(
        "kafka-topics.sh",
        "--describe",
        "--bootstrap-server",
        BOOTSTRAP_INTERNAL,
        "--topic",
        topic,
        broker=broker,
    )
    return proc.stdout


def parse_topic_describe(output):
    partitions = {}
    pattern = re.compile(
        r"Topic:\s+(?P<topic>\S+)\s+Partition:\s+(?P<partition>\d+)\s+Leader:\s+(?P<leader>-?\d+)\s+Replicas:\s+(?P<replicas>[\d,]+)\s+Isr:\s+(?P<isr>[\d,]*)"
    )
    for line in output.splitlines():
        match = pattern.search(line.strip())
        if not match:
            continue
        replicas = [int(value) for value in match.group("replicas").split(",") if value]
        isr = [int(value) for value in match.group("isr").split(",") if value]
        partitions[int(match.group("partition"))] = {
            "leader": int(match.group("leader")),
            "replicas": replicas,
            "isr": isr,
        }
    return partitions


def wait_for_isr(topic, expected_partitions, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            partitions = parse_topic_describe(describe_topic(topic))
            if len(partitions) == expected_partitions and all(
                len(row["isr"]) == len(row["replicas"]) and row["leader"] in row["isr"]
                for row in partitions.values()
            ):
                return partitions
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"topic {topic} did not reach a full ISR")


def write_jsonl(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True) + "\n")


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def write_transcript(name, lines):
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
    path = TRANSCRIPTS / name
    path.write_text("\n".join(str(line) for line in lines).rstrip() + "\n", encoding="utf-8")
    return path


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def percentile(values, pct):
    values = [value for value in values if value is not None]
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


def round_or_none(value, digits=2):
    return None if value is None else round(value, digits)


def display_ms(value):
    return "n/a" if value is None else f"{value}ms"


def load_results():
    if RESULTS_JSON.exists():
        return json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    return {
        "methodology": {
            "measuredAt": date.today().isoformat(),
            "kafkaImage": KAFKA_IMAGE,
            "client": "confluent-kafka-python 2.12.2",
            "environment": "Docker Desktop on Windows; values are reproducible shapes and orders of magnitude, not production SLOs",
            "topology": "3 combined broker/controller KRaft nodes, RF=3 topics unless the drill says otherwise",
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


def update_experiment(name, value):
    data = load_results()
    data["experiments"][name] = value
    save_results(data)


class ProducerProbe(threading.Thread):
    """Timestamped producer used by the failover and reassignment drills."""

    def __init__(self, topic, run_id, bootstrap=BOOTSTRAP_HOST, interval=0.025, payload_bytes=768, delivery_timeout_ms=20000, compression="lz4"):
        super().__init__(daemon=True)
        self.topic = topic
        self.run_id = run_id
        self.bootstrap = bootstrap
        self.interval = interval
        self.payload_bytes = payload_bytes
        self.delivery_timeout_ms = delivery_timeout_ms
        self.compression = compression
        self.stop_event = threading.Event()
        self.events = []
        self.lock = threading.Lock()
        self.started_monotonic = None
        self.error = None

    def elapsed_ms(self):
        if self.started_monotonic is None:
            return 0
        return round((time.monotonic() - self.started_monotonic) * 1000, 2)

    def record(self, record):
        with self.lock:
            self.events.append(record)

    def stop(self):
        self.stop_event.set()

    def run(self):
        self.started_monotonic = time.monotonic()
        producer = Producer(
            {
                "bootstrap.servers": self.bootstrap,
                "acks": "all",
                "enable.idempotence": True,
                "retries": 8,
                "delivery.timeout.ms": self.delivery_timeout_ms,
                "request.timeout.ms": 2000,
                "linger.ms": 5,
                "compression.type": self.compression,
                "client.id": f"probe-{self.run_id}",
            }
        )
        seq = 0
        try:
            while not self.stop_event.is_set():
                enqueued_mono = time.monotonic()
                enqueued_elapsed = self.elapsed_ms()
                filler_len = max(32, self.payload_bytes - 90)
                payload = (
                    json.dumps({"seq": seq, "runId": self.run_id, "enqueuedMs": enqueued_elapsed}, separators=(",", ":"))
                    + "|"
                    + ("x" * filler_len)
                ).encode("utf-8")[: self.payload_bytes]

                def delivery_callback(err, msg, sequence=seq, enqueue_mono=enqueued_mono, enqueue_elapsed=enqueued_elapsed):
                    latency = (time.monotonic() - enqueue_mono) * 1000
                    self.record(
                        {
                            "type": "delivery",
                            "runId": self.run_id,
                            "seq": sequence,
                            "elapsedMs": round(enqueue_elapsed + latency, 2),
                            "enqueuedMs": enqueue_elapsed,
                            "latencyMs": round(latency, 2),
                            "outcome": "ok" if err is None else "failed",
                            "error": None if err is None else str(err),
                            "partition": None if msg is None else msg.partition(),
                            "offset": None if msg is None else msg.offset(),
                            "epoch": time.time(),
                        }
                    )

                while True:
                    try:
                        producer.produce(
                            self.topic,
                            key=str(seq).encode("utf-8"),
                            value=payload,
                            on_delivery=delivery_callback,
                        )
                        break
                    except BufferError:
                        self.record({"type": "backpressure", "runId": self.run_id, "elapsedMs": self.elapsed_ms(), "epoch": time.time()})
                        producer.poll(0.01)
                producer.poll(0)
                seq += 1
                time.sleep(self.interval)
        except Exception as exc:  # recorded so the drill fails with context
            self.error = repr(exc)
        finally:
            try:
                producer.flush(8)
            except Exception as exc:
                self.error = self.error or repr(exc)


def produce_batch(topic, count, label, acks, delivery_timeout_ms=3500, partition=0, start_seq=0):
    events = []

    def callback(err, msg, sequence, enqueue_mono, enqueued_elapsed):
        latency = (time.monotonic() - enqueue_mono) * 1000
        events.append(
            {
                "type": "delivery",
                "label": label,
                "seq": sequence,
                "enqueuedMs": enqueued_elapsed,
                "elapsedMs": round(enqueued_elapsed + latency, 2),
                "latencyMs": round(latency, 2),
                "outcome": "ok" if err is None else "failed",
                "error": None if err is None else str(err),
                "partition": None if msg is None else msg.partition(),
                "offset": None if msg is None else msg.offset(),
            }
        )

    producer = Producer(
        {
            "bootstrap.servers": BOOTSTRAP_HOST,
            "acks": acks,
            "enable.idempotence": acks in {"all", "-1"},
            "retries": 2,
            "delivery.timeout.ms": delivery_timeout_ms,
            "request.timeout.ms": min(2000, delivery_timeout_ms),
            "linger.ms": 0,
            "client.id": f"durability-{label}",
        }
    )
    started = time.monotonic()
    for seq in range(start_seq, start_seq + count):
        enqueued_elapsed = round((time.monotonic() - started) * 1000, 2)
        payload = json.dumps({"kind": label, "seq": seq}, separators=(",", ":")).encode("utf-8")
        producer.produce(
            topic,
            key=str(seq).encode("utf-8"),
            value=payload,
            partition=partition,
            on_delivery=lambda err, msg, sequence=seq, enqueue_mono=time.monotonic(), enqueued=enqueued_elapsed: callback(
                err, msg, sequence, enqueue_mono, enqueued
            ),
        )
        producer.poll(0)
    producer.flush(delivery_timeout_ms / 1000 + 2)
    producer.poll(0.1)
    return sorted(events, key=lambda event: event["seq"])


def wait_for_replacement_leader(topic, partition, dead_broker, timeout=30):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            row = parse_topic_describe(describe_topic(topic, broker=running_broker())).get(partition)
            if row and row["leader"] not in {-1, dead_broker}:
                return row
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"partition {topic}-{partition} did not elect a replacement leader")


def consume_partition_records(topic, partition=0, idle_timeout=2.0):
    from confluent_kafka import Consumer, TopicPartition

    consumer = Consumer(
        {
            "bootstrap.servers": BOOTSTRAP_HOST,
            "group.id": f"durability-reader-{int(time.time() * 1000)}",
            "enable.auto.commit": False,
            "auto.offset.reset": "earliest",
            "client.id": "durability-reader",
        }
    )
    tp = TopicPartition(topic, partition, 0)
    consumer.assign([tp])
    records = []
    last_message = time.monotonic()
    try:
        while time.monotonic() - last_message < idle_timeout:
            msg = consumer.poll(0.5)
            if msg is None:
                continue
            if msg.error():
                continue
            last_message = time.monotonic()
            try:
                payload = json.loads(msg.value().decode("utf-8"))
            except Exception:
                payload = {"raw": msg.value().decode("utf-8", errors="replace")}
            records.append(
                {
                    "partition": msg.partition(),
                    "offset": msg.offset(),
                    "key": None if msg.key() is None else msg.key().decode("utf-8"),
                    "payload": payload,
                }
            )
    finally:
        consumer.close()
    return records


def durability_drill():
    """Show the difference between a success acknowledgement and an ambiguous failure."""
    topic = "production-durability-events"
    transcript = [
        "# Durability acknowledgement drill",
        f"{KAFKA_IMAGE}; one RF=2 partition; the follower is paused only long enough to prevent replication without leaving the ISR",
        "The producer writes five control records before the pause, then twenty critical records while replication is impossible.",
        "",
    ]
    rows = []
    cluster_up(clean=False)
    scenarios = (
        {"label": "acks1", "acks": "1", "minIsr": 2, "deliveryTimeoutMs": 3500},
        {"label": "acksall-minisr2", "acks": "all", "minIsr": 2, "deliveryTimeoutMs": 3500},
    )
    for scenario in scenarios:
        create_topic(
            topic,
            partitions=1,
            replication_factor=2,
            configs={"min.insync.replicas": scenario["minIsr"], "unclean.leader.election.enable": "false"},
        )
        initial = wait_for_isr(topic, 1)
        leader = initial[0]["leader"]
        follower = next(replica for replica in initial[0]["replicas"] if replica != leader)

        control_events = produce_batch(topic, 5, f"{scenario['label']}-control", scenario["acks"], start_seq=0)
        docker("pause", BROKERS[follower])
        critical_events = []
        try:
            critical_events = produce_batch(
                topic,
                20,
                f"{scenario['label']}-critical",
                scenario["acks"],
                delivery_timeout_ms=scenario["deliveryTimeoutMs"],
                start_seq=100,
            )
            docker("kill", BROKERS[leader])
        finally:
            docker("unpause", BROKERS[follower], check=False)
        replacement = wait_for_replacement_leader(topic, 0, leader, timeout=35)
        consumed = consume_partition_records(topic, 0)
        consumed_critical = sorted(
            record["payload"]["seq"]
            for record in consumed
            if isinstance(record.get("payload"), dict) and str(record["payload"].get("kind", "")).endswith("critical")
        )
        acked_critical = sorted(event["seq"] for event in critical_events if event["outcome"] == "ok")
        failed_critical = sorted(event["seq"] for event in critical_events if event["outcome"] != "ok")
        silently_lost = sorted(set(acked_critical) - set(consumed_critical))
        ambiguous_lost = sorted(set(failed_critical) - set(consumed_critical))
        raw_path = RAW / f"durability-{scenario['label']}.jsonl"
        write_jsonl(
            raw_path,
            [
                {**event, "type": "controlDelivery"}
                for event in control_events
            ]
            + [
                {**event, "type": "criticalDelivery"}
                for event in critical_events
            ]
            + [
                {"type": "consumed", **record}
                for record in consumed
            ],
        )
        row = {
            "scenario": scenario["label"],
            "acks": scenario["acks"],
            "minIsr": scenario["minIsr"],
            "leader": leader,
            "follower": follower,
            "replacementLeader": replacement["leader"],
            "controlAcked": sum(1 for event in control_events if event["outcome"] == "ok"),
            "criticalAcked": len(acked_critical),
            "criticalFailed": len(failed_critical),
            "criticalSurvived": len(consumed_critical),
            "silentlyLostAcked": len(silently_lost),
            "ambiguousLost": len(ambiguous_lost),
            "firstCriticalError": next((event["error"] for event in critical_events if event["error"]), None),
            "rawLog": f"results/raw/{raw_path.name}",
        }
        rows.append(row)
        transcript.append(
            f"{scenario['label']}: critical acked={row['criticalAcked']} failed={row['criticalFailed']} survived={row['criticalSurvived']}; silently lost acked={row['silentlyLostAcked']}; ambiguous lost={row['ambiguousLost']}"
        )
        transcript.append(f"  first error: {row['firstCriticalError'] or 'none'}")
        transcript.append("")
        docker("start", BROKERS[leader])
        wait_for_cluster()
        wait_for_isr(topic, 1, timeout=45)
    write_transcript("durability-drill.txt", transcript)
    write_csv(RESULTS / "durability-summary.csv", rows)
    update_experiment("durabilityAcks", {"runs": rows})
    return rows


def quota_client_config(entity_name, quota_bytes=None):
    args = [
        "--alter",
        "--bootstrap-server",
        BOOTSTRAP_INTERNAL,
        "--entity-type",
        "clients",
        "--entity-name",
        entity_name,
    ]
    if quota_bytes is None:
        args.extend(["--delete-config", "producer_byte_rate"])
    else:
        args.extend(["--add-config", f"producer_byte_rate={quota_bytes}"])
    return kafka_exec("kafka-configs.sh", *args, check=False)


def window_latencies(events, start_epoch, end_epoch):
    return [
        event["latencyMs"]
        for event in events
        if event.get("type") == "delivery" and event["outcome"] == "ok" and start_epoch <= event["epoch"] < end_epoch
    ]


def quota_phase_row(events, start_epoch, end_epoch):
    latencies = window_latencies(events, start_epoch, end_epoch)
    deliveries = [
        event
        for event in events
        if event.get("type") == "delivery" and start_epoch <= event["epoch"] < end_epoch
    ]
    seconds = max(end_epoch - start_epoch, 0.001)
    return {
        "acksPerSecond": round(len(deliveries) / seconds, 2),
        "p50LatencyMs": round_or_none(percentile(latencies, 50)),
        "p99LatencyMs": round_or_none(percentile(latencies, 99)),
        "maxLatencyMs": round_or_none(max(latencies) if latencies else None),
        "failedDeliveries": sum(1 for event in deliveries if event["outcome"] != "ok"),
    }


def quota_drill():
    """Measure a noisy producer before and after a client-id produce quota."""
    topic = "production-quota-events"
    quota = 2 * 1024 * 1024
    transcript = [
        "# Quota noisy-neighbor drill",
        f"{KAFKA_IMAGE}; baseline producer writes 1 KiB records while a noisy producer writes 16 KiB records as fast as the probe loop allows",
        f"The quota applied to the noisy client id is producer_byte_rate={quota}.",
        "",
    ]
    cluster_up(clean=False)
    create_topic(topic, partitions=12, replication_factor=3, configs={"min.insync.replicas": 2})
    baseline = ProducerProbe(topic, "quota-baseline", interval=0.01, payload_bytes=1024, delivery_timeout_ms=10000)
    noisy = ProducerProbe(topic, "quota-noisy", interval=0.001, payload_bytes=16384, delivery_timeout_ms=10000, compression="none")
    baseline.start()
    time.sleep(4)
    phase0_end = time.time()
    noisy.start()
    time.sleep(8)
    phase1_end = time.time()
    quota_result = quota_client_config("probe-quota-noisy", quota)
    time.sleep(8)
    phase2_end = time.time()
    noisy.stop()
    noisy.join(timeout=5)
    time.sleep(3)
    phase3_end = time.time()
    baseline.stop()
    baseline.join(timeout=5)
    quota_client_config("probe-quota-noisy", None)
    if baseline.error or noisy.error:
        raise RuntimeError(f"quota probe failed: baseline={baseline.error} noisy={noisy.error}")

    raw_path = RAW / "quota-noisy-neighbor.jsonl"
    phase_markers = [
        {"type": "phase", "phase": "baseline-alone-end", "epoch": phase0_end},
        {"type": "phase", "phase": "noisy-unthrottled-end-quota-applied", "epoch": phase1_end},
        {"type": "phase", "phase": "noisy-throttled-end", "epoch": phase2_end},
        {"type": "phase", "phase": "recovery-end", "epoch": phase3_end},
    ]
    write_jsonl(
        raw_path,
        phase_markers
        + [{**event, "client": "baseline"} for event in baseline.events]
        + [{**event, "client": "noisy"} for event in noisy.events],
    )

    windows = {
        "baselineAlone": (phase0_end - 3, phase0_end),
        "noisyUnthrottled": (phase0_end + 1, phase1_end),
        "noisyThrottled": (phase1_end + 1, phase2_end),
        "recovery": (phase2_end + 0.5, phase3_end),
    }
    rows = []
    for client, probe in (("baseline", baseline), ("noisy", noisy)):
        for phase, (start, end) in windows.items():
            row = {"client": client, "phase": phase, **quota_phase_row(probe.events, start, end)}
            rows.append(row)
    summary = {
        "requestedProducerByteRate": quota,
        "quotaCommandAccepted": quota_result.returncode == 0,
        "quotaCommandOutput": (quota_result.stdout or quota_result.stderr).strip()[-500:],
        "rawLog": f"results/raw/{raw_path.name}",
        "rows": rows,
    }
    for phase in windows:
        base = next(row for row in rows if row["client"] == "baseline" and row["phase"] == phase)
        noise = next(row for row in rows if row["client"] == "noisy" and row["phase"] == phase)
        transcript.append(
            f"{phase}: baseline {base['acksPerSecond']} ack/s p99={display_ms(base['p99LatencyMs'])}; noisy {noise['acksPerSecond']} ack/s p99={display_ms(noise['p99LatencyMs'])}"
        )
    write_transcript("quota-drill.txt", transcript)
    write_csv(RESULTS / "quota-summary.csv", rows)
    update_experiment("quotaNoisyNeighbor", summary)
    return rows


def controller_status(broker=1):
    proc = kafka_exec(
        "kafka-metadata-quorum.sh",
        "--bootstrap-server",
        BOOTSTRAP_INTERNAL,
        "describe",
        "--status",
        broker=broker,
        check=False,
    )
    output = (proc.stdout or "") + (proc.stderr or "")
    match = re.search(r"LeaderId:\s*(\d+)", output)
    return {
        "returncode": proc.returncode,
        "leaderId": int(match.group(1)) if match else None,
        "output": output.strip(),
    }


def controller_drill():
    """Measure control-plane recovery while the data plane keeps writing on unaffected brokers."""
    topic = "production-controller-events"
    transcript = [
        "# Controller failover drill",
        f"{KAFKA_IMAGE}; the write topic is manually restricted to the two brokers that do not host the active controller",
        "That separation makes control-plane recovery visible without confusing it with partition leadership loss.",
        "",
    ]
    rows = []
    cluster_up(clean=False)
    initial_status = controller_status()
    victim = initial_status["leaderId"]
    if victim not in BROKERS:
        raise RuntimeError(f"could not identify active controller: {initial_status['output'][:500]}")
    healthy = [broker for broker in (1, 2, 3) if broker != victim]
    first, second = healthy
    assignment = ",".join(f"{first}:{second}" if partition % 2 == 0 else f"{second}:{first}" for partition in range(4))
    create_topic(
        topic,
        partitions=4,
        replication_factor=2,
        configs={"min.insync.replicas": 1},
        replica_assignment=assignment,
    )
    probe = ProducerProbe(topic, "controller-drill", interval=0.025, payload_bytes=768)
    probe.start()
    time.sleep(3)
    kill_ms = probe.elapsed_ms()
    docker("kill", BROKERS[victim])
    admin_topic = f"controller-admin-probe-{int(time.time())}"
    admin_started = time.monotonic()
    admin_proc = kafka_exec(
        "kafka-topics.sh",
        "--create",
        "--bootstrap-server",
        BOOTSTRAP_INTERNAL,
        "--topic",
        admin_topic,
        "--partitions",
        "1",
        "--replication-factor",
        "2",
        broker=healthy[0],
        check=False,
    )
    admin_ms = (time.monotonic() - admin_started) * 1000
    new_status = controller_status(broker=healthy[0])
    time.sleep(5)
    probe.stop()
    probe.join(timeout=5)
    docker("start", BROKERS[victim])
    wait_for_cluster()
    if probe.error:
        raise RuntimeError(f"controller drill producer failed: {probe.error}")

    raw_path = RAW / "controller-failover.jsonl"
    write_jsonl(raw_path, probe.events)
    deliveries = [event for event in probe.events if event.get("type") == "delivery"]
    after = [event for event in deliveries if event["enqueuedMs"] >= kill_ms]
    before = [event for event in deliveries if event["enqueuedMs"] < kill_ms and event["elapsedMs"] <= kill_ms]
    row = {
        "victimController": victim,
        "newController": new_status["leaderId"],
        "adminCreateMs": round_or_none(admin_ms),
        "adminCreateAccepted": admin_proc.returncode == 0,
        "adminCreateOutput": (admin_proc.stdout or admin_proc.stderr).strip()[-800:],
        "writesBeforeKill": len(before),
        "writesAfterKill": len(after),
        "failedWritesAfterKill": sum(1 for event in after if event["outcome"] != "ok"),
        "p99WriteLatencyAfterMs": round_or_none(percentile([event["latencyMs"] for event in after if event["outcome"] == "ok"], 99)),
        "maxWriteLatencyAfterMs": round_or_none(max((event["latencyMs"] for event in after if event["outcome"] == "ok"), default=None)),
        "rawLog": f"results/raw/{raw_path.name}",
    }
    rows.append(row)
    transcript.extend(
        [
            f"killed active controller {victim}; replacement reported as {row['newController']}",
            f"admin topic create accepted={row['adminCreateAccepted']} after {row['adminCreateMs']}ms",
            f"unaffected data-plane writes after kill={row['writesAfterKill']}; failures={row['failedWritesAfterKill']}; p99={row['p99WriteLatencyAfterMs']}ms",
        ]
    )
    write_transcript("controller-drill.txt", transcript)
    write_csv(RESULTS / "controller-summary.csv", rows)
    update_experiment("controllerFailover", {"runs": rows})
    return rows


def analyze_failover_events(events, kill_ms, affected_partitions):
    deliveries = [event for event in events if event.get("type") == "delivery"]
    before = [event for event in deliveries if event["enqueuedMs"] < kill_ms and event["elapsedMs"] <= kill_ms]
    inflight = [event for event in deliveries if event["enqueuedMs"] < kill_ms and event["elapsedMs"] > kill_ms]
    after = [event for event in deliveries if event["enqueuedMs"] >= kill_ms]
    impact = inflight + after
    affected = [event for event in deliveries if event.get("partition") in affected_partitions]
    failed_after = [event for event in impact if event["outcome"] != "ok"]
    backpressure = [event for event in events if event.get("type") == "backpressure" and event["elapsedMs"] >= kill_ms]

    lat_before = [event["latencyMs"] for event in before if event["outcome"] == "ok"]
    lat_after = [event["latencyMs"] for event in impact if event["outcome"] == "ok"]
    impacted_ok = [event for event in affected if event["elapsedMs"] > kill_ms and event["outcome"] == "ok"]
    first_impacted_ok = min((event["elapsedMs"] for event in impacted_ok), default=None)

    per_partition_windows = []
    for partition in affected_partitions:
        rows = [event for event in affected if event.get("partition") == partition and event["outcome"] == "ok"]
        before_rows = [event for event in rows if event["elapsedMs"] <= kill_ms]
        after_rows = [event for event in rows if event["elapsedMs"] > kill_ms]
        if before_rows and after_rows:
            first_after = min(event["elapsedMs"] for event in after_rows)
            per_partition_windows.append(max(first_after - kill_ms, 0))

    return {
        "writesBeforeKill": len(before),
        "inflightAtKill": len(inflight),
        "writesAfterKill": len(after),
        "writesInImpactWindow": len(impact),
        "failuresAfterKill": len(failed_after),
        "backpressureEventsAfterKill": len(backpressure),
        "affectedPartitions": sorted(affected_partitions),
        "firstAckOnAffectedPartitionMs": round_or_none(None if first_impacted_ok is None else first_impacted_ok - kill_ms),
        "maxPartitionAckWindowMs": round_or_none(max(per_partition_windows) if per_partition_windows else None),
        "p50LatencyBeforeMs": round_or_none(percentile(lat_before, 50)),
        "p99LatencyBeforeMs": round_or_none(percentile(lat_before, 99)),
        "maxLatencyBeforeMs": round_or_none(max(lat_before) if lat_before else None),
        "p50LatencyAfterMs": round_or_none(percentile(lat_after, 50)),
        "p99LatencyAfterMs": round_or_none(percentile(lat_after, 99)),
        "maxLatencyAfterMs": round_or_none(max(lat_after) if lat_after else None),
        "deliveryEvents": len(deliveries),
    }


def poll_failover_state(topic, probe, victim, affected_partitions, kill_ms, duration_ms=12000):
    """Poll topic metadata while a broker is down and record rough failover milestones."""
    first_leader_ms = None
    first_isr_shrink_ms = None
    max_degraded = 0
    samples = []
    healthy_broker = (victim % 3) + 1
    started = time.monotonic()
    while (time.monotonic() - started) * 1000 < duration_ms:
        try:
            output = kafka_exec(
                "kafka-topics.sh",
                "--describe",
                "--bootstrap-server",
                BOOTSTRAP_INTERNAL,
                "--topic",
                topic,
                broker=healthy_broker,
                check=False,
            ).stdout
            parts = parse_topic_describe(output)
            elapsed = probe.elapsed_ms() - kill_ms
            degraded = sum(
                1
                for row in parts.values()
                if row["leader"] == -1 or len(row["isr"]) < len(row["replicas"])
            )
            max_degraded = max(max_degraded, degraded)
            leaders_ready = bool(parts) and all(
                parts.get(partition, {}).get("leader") not in {-1, victim}
                for partition in affected_partitions
            )
            if degraded and first_isr_shrink_ms is None:
                first_isr_shrink_ms = elapsed
            if leaders_ready and first_leader_ms is None:
                first_leader_ms = elapsed
            samples.append(
                {
                    "elapsedAfterKillMs": round(elapsed, 2),
                    "degradedPartitions": degraded,
                    "affectedLeadersReady": leaders_ready,
                }
            )
        except Exception:
            pass
        time.sleep(0.4)
    return {
        "firstLeaderRecoveryMs": round_or_none(first_leader_ms),
        "firstIsrShrinkMs": round_or_none(first_isr_shrink_ms),
        "maxDegradedPartitions": max_degraded,
        "samples": samples,
    }


def failover_drill(runs=1):
    topic = "production-failover-events"
    rows = []
    transcript = [
        "# Broker failover drill",
        f"{KAFKA_IMAGE}; producer acks=all, enable.idempotence=true, delivery timeout 20000ms",
        "One broker is killed during a continuous write probe; affected partitions are those it led before the kill.",
        "",
    ]
    cluster_up(clean=False)
    for run_id in range(1, runs + 1):
        create_topic(topic, partitions=12, replication_factor=3, configs={"min.insync.replicas": 2})
        before_parts = wait_for_isr(topic, 12)
        leader_counts = Counter(row["leader"] for row in before_parts.values())
        victim = leader_counts.most_common(1)[0][0]
        affected_partitions = sorted(partition for partition, row in before_parts.items() if row["leader"] == victim)

        probe = ProducerProbe(topic, f"failover-{run_id}")
        probe.start()
        time.sleep(3)
        kill_started_ms = probe.elapsed_ms()
        docker("kill", BROKERS[victim])
        kill_ms = probe.elapsed_ms()
        failover_state = poll_failover_state(topic, probe, victim, affected_partitions, kill_ms)
        docker("start", BROKERS[victim])
        wait_for_cluster()
        recovered_parts = wait_for_isr(topic, 12, timeout=45)
        probe.stop()
        probe.join(timeout=5)
        if probe.error:
            raise RuntimeError(f"producer probe failed: {probe.error}")

        raw_path = RAW / f"broker-failover-run{run_id}.jsonl"
        write_jsonl(raw_path, probe.events)
        analysis = analyze_failover_events(probe.events, kill_ms, affected_partitions)
        row = {
            "run": run_id,
            "victimBroker": victim,
            "killMs": round(kill_ms, 2),
            "killCommandMs": round(kill_ms - kill_started_ms, 2),
            **{key: value for key, value in failover_state.items() if key != "samples"},
            "recoveredFullIsr": all(len(row["isr"]) == len(row["replicas"]) for row in recovered_parts.values()),
            "rawLog": f"results/raw/{raw_path.name}",
            **analysis,
        }
        rows.append(row)
        transcript.extend(
            [
                f"run {run_id}: killed broker {victim}; affected_partitions={','.join(map(str, affected_partitions))}",
                f"  ack on affected partitions after {row['firstAckOnAffectedPartitionMs']}ms; max per-partition window {row['maxPartitionAckWindowMs']}ms",
                f"  latency p99 before/after kill: {row['p99LatencyBeforeMs']}ms / {row['p99LatencyAfterMs']}ms; max after {row['maxLatencyAfterMs']}ms",
                f"  failed deliveries after kill={row['failuresAfterKill']}; backpressure events={row['backpressureEventsAfterKill']}; first replacement leader≈{display_ms(row['firstLeaderRecoveryMs'])}",
                "",
            ]
        )
    write_transcript("broker-failover-drill.txt", transcript)
    write_csv(RESULTS / "broker-failover-summary.csv", rows)
    update_experiment("brokerFailover", {"runs": rows})
    return rows


def start_member(protocol, group, topic, member, output_path):
    cmd = [
        sys.executable,
        str(ROOT / "scripts" / "rebalance_member.py"),
        "--protocol",
        protocol,
        "--group",
        group,
        "--topic",
        topic,
        "--member",
        str(member),
        "--output",
        str(output_path),
        "--bootstrap",
        BOOTSTRAP_HOST,
    ]
    return subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def stop_process(proc, timeout=8):
    if proc.poll() is not None:
        return
    proc.terminate()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(timeout=3)


def event_partitions(event):
    return {partition["partition"] for partition in event.get("partitions", [])}


def assignment_state(events, protocol, before_epoch=None):
    assigned = set()
    ordered = sorted(events, key=lambda item: item["epoch"])
    for event in ordered:
        if before_epoch is not None and event["epoch"] >= before_epoch:
            break
        parts = event_partitions(event)
        if event.get("type") == "assign":
            assigned = parts if protocol == "classic" else assigned | parts
        elif event.get("type") in {"revoke", "lost"}:
            assigned -= parts
    return assigned


def longest_consume_gap_in_window(times, start_epoch, end_epoch):
    """Longest consume-event gap intersecting a time window, including boundary events."""
    ordered = sorted(times)
    before = max((value for value in ordered if value <= start_epoch), default=None)
    inside = [value for value in ordered if start_epoch < value <= end_epoch]
    after = min((value for value in ordered if value > end_epoch), default=None)
    points = []
    if before is not None:
        points.append(before)
    points.extend(inside)
    if after is not None:
        points.append(after)
    points = sorted(set(points))
    gaps = []
    for left, right in zip(points, points[1:]):
        if right >= start_epoch and left <= end_epoch:
            gaps.append((right - left) * 1000)
    return max(gaps) if gaps else None


def analyze_rebalance(raw_paths, join_epoch, protocol):
    member_rows = []
    callback_windows = []
    same_owner_gaps = []
    same_owner_ratios = []
    revoked_fractions = []
    revoke_delays = []
    all_events = []
    for path in raw_paths.values():
        if Path(path).exists():
            all_events.extend(read_jsonl(path))
    consume_times = [event["epoch"] for event in all_events if event.get("type") == "consume"]
    first_group_revoke = min(
        (
            event["epoch"]
            for event in all_events
            if event.get("type") in {"revoke", "lost"} and event["epoch"] >= join_epoch
        ),
        default=None,
    )
    baseline_group_gap = None
    post_revoke_group_gap = None
    if first_group_revoke is not None:
        baseline_group_gap = longest_consume_gap_in_window(consume_times, join_epoch - 1, join_epoch)
        post_revoke_group_gap = longest_consume_gap_in_window(consume_times, first_group_revoke, first_group_revoke + 1)

    for member, path in raw_paths.items():
        events = read_jsonl(path) if Path(path).exists() else []
        revocations = [event for event in events if event.get("type") in {"revoke", "lost"} and event["epoch"] >= join_epoch]
        if not revocations:
            member_rows.append({"member": member, "error": "no revocation after join"})
            continue
        first_revoke = min(revocations, key=lambda event: event["epoch"])
        revoke_epoch = first_revoke["epoch"]
        initial_assignment = assignment_state(events, protocol, revoke_epoch)
        final_assignment = assignment_state(events, protocol)
        revoked = event_partitions(first_revoke)
        retained = initial_assignment - revoked
        same_owner_after = initial_assignment & final_assignment
        assignments = [event for event in events if event.get("type") == "assign" and event["epoch"] >= revoke_epoch]
        callback_window = None
        if assignments:
            callback_window = (min(event["epoch"] for event in assignments) - revoke_epoch) * 1000
            callback_windows.append(callback_window)

        partition_rows = []
        for partition in sorted(same_owner_after):
            times = sorted(
                event["epoch"]
                for event in events
                if event.get("type") == "consume" and event.get("partition") == partition
            )
            before = [value for value in times if value <= revoke_epoch]
            after = [value for value in times if value > revoke_epoch]
            if not before or not after:
                continue
            crossing_gap = (after[0] - before[-1]) * 1000
            baseline_window = [value for value in times if revoke_epoch - 5 <= value <= revoke_epoch]
            baseline_gap = None
            if len(baseline_window) >= 2:
                baseline_gap = max((right - left) * 1000 for left, right in zip(baseline_window, baseline_window[1:]))
            ratio = crossing_gap / baseline_gap if baseline_gap else None
            partition_rows.append(
                {
                    "partition": partition,
                    "crossingGapMs": round_or_none(crossing_gap),
                    "baselineGapMs": round_or_none(baseline_gap),
                    "gapRatio": round_or_none(ratio),
                }
            )
            same_owner_gaps.append(crossing_gap)
            if ratio:
                same_owner_ratios.append(ratio)
        revoked_fraction = len(revoked) / len(initial_assignment) if initial_assignment else None
        if revoked_fraction is not None:
            revoked_fractions.append(revoked_fraction)
        revoke_delay = (revoke_epoch - join_epoch) * 1000
        revoke_delays.append(revoke_delay)
        member_rows.append(
            {
                "member": member,
                "callbackWindowMs": round_or_none(callback_window),
                "initialPartitions": len(initial_assignment),
                "revokedPartitions": len(revoked),
                "revokedPartitionFraction": round_or_none(revoked_fraction),
                "retainedPartitions": len(retained),
                "sameOwnerPartitionsAfter": len(same_owner_after),
                "joinToFirstRevokeMs": round_or_none(revoke_delay),
                "maxSameOwnerPartitionGapMs": round_or_none(max((row["crossingGapMs"] or 0) for row in partition_rows) if partition_rows else None),
                "sameOwnerPartitionGaps": partition_rows,
                "consumeEvents": sum(1 for event in events if event.get("type") == "consume"),
            }
        )
    return {
        "members": member_rows,
        "meanCallbackWindowMs": round_or_none(statistics.mean(callback_windows) if callback_windows else None),
        "maxCallbackWindowMs": round_or_none(max(callback_windows) if callback_windows else None),
        "meanRevokedPartitionFraction": round_or_none(statistics.mean(revoked_fractions) if revoked_fractions else None),
        "meanSameOwnerPartitionGapMs": round_or_none(statistics.mean(same_owner_gaps) if same_owner_gaps else None),
        "maxSameOwnerPartitionGapMs": round_or_none(max(same_owner_gaps) if same_owner_gaps else None),
        "maxSameOwnerPartitionGapRatio": round_or_none(max(same_owner_ratios) if same_owner_ratios else None),
        "meanJoinToFirstRevokeMs": round_or_none(statistics.mean(revoke_delays) if revoke_delays else None),
        "baselineGroupConsumeGapMs": round_or_none(baseline_group_gap),
        "postRevokeGroupConsumeGapMs": round_or_none(post_revoke_group_gap),
    }


def wait_for_member_consumption(paths, minimum_events=8, timeout=30):
    deadline = time.time() + timeout
    counts = []
    while time.time() < deadline:
        counts = []
        for path in paths.values():
            if not Path(path).exists():
                counts.append(0)
                continue
            counts.append(sum(1 for event in read_jsonl(path) if event.get("type") == "consume"))
        if counts and all(count >= minimum_events for count in counts):
            return counts
        time.sleep(0.25)
    raise TimeoutError(f"members did not reach sustained consumption: {counts}")


def aggregate_rebalance_rounds(protocol, rounds):
    def values(key):
        return [row[key] for row in rounds if row.get(key) is not None]

    def mean_key(key):
        vals = values(key)
        return round_or_none(statistics.mean(vals) if vals else None)

    return {
        "protocol": protocol,
        "roundCount": len(rounds),
        "rounds": rounds,
        "meanCallbackWindowMs": mean_key("meanCallbackWindowMs"),
        "maxCallbackWindowMs": round_or_none(max(values("maxCallbackWindowMs")) if values("maxCallbackWindowMs") else None),
        "meanRevokedPartitionFraction": mean_key("meanRevokedPartitionFraction"),
        "meanSameOwnerPartitionGapMs": mean_key("meanSameOwnerPartitionGapMs"),
        "maxSameOwnerPartitionGapMs": round_or_none(max(values("maxSameOwnerPartitionGapMs")) if values("maxSameOwnerPartitionGapMs") else None),
        "maxSameOwnerPartitionGapRatio": round_or_none(max(values("maxSameOwnerPartitionGapRatio")) if values("maxSameOwnerPartitionGapRatio") else None),
        "meanJoinToFirstRevokeMs": mean_key("meanJoinToFirstRevokeMs"),
        "meanBaselineGroupConsumeGapMs": mean_key("baselineGroupConsumeGapMs"),
        "meanPostRevokeGroupConsumeGapMs": mean_key("postRevokeGroupConsumeGapMs"),
        "maxPostRevokeGroupConsumeGapMs": round_or_none(max(values("postRevokeGroupConsumeGapMs")) if values("postRevokeGroupConsumeGapMs") else None),
    }


def rebalance_drill(rounds=2):
    topic = "production-rebalance-events"
    transcript = [
        "# Consumer rebalance drill",
        f"{KAFKA_IMAGE}; confluent-kafka-python 2.12.2; two established members, third member joins under load",
        "The classic client uses eager rebalancing; group.protocol=consumer uses broker-driven incremental KIP-848 rebalancing.",
        "Group-wide consume gaps after the first revocation are the client-visible continuity metric; same-owner partition gaps remain raw diagnostics and include normal poll cadence. Callback windows are only the revoke-to-assign callback interval.",
        "",
    ]
    rows = []
    cluster_up(clean=False)
    for protocol in ("classic", "consumer"):
        protocol_rounds = []
        for round_id in range(1, rounds + 1):
            run_topic = f"{topic}-{protocol}-r{round_id}"
            create_topic(run_topic, partitions=12, replication_factor=3, configs={"min.insync.replicas": 2})
            producer = ProducerProbe(run_topic, f"rebalance-{protocol}-r{round_id}", interval=0.005, payload_bytes=256)
            producer.start()
            group = f"rebalance-{protocol}-{int(time.time() * 1000)}"
            raw_paths = {}
            processes = []
            try:
                for member in (1, 2):
                    path = RAW / f"rebalance-{protocol}-r{round_id}-member{member}.jsonl"
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("", encoding="utf-8")
                    raw_paths[member] = path
                    processes.append((member, start_member(protocol, group, run_topic, member, path)))
                initial_counts = wait_for_member_consumption(raw_paths)
                time.sleep(4)
                join_epoch = time.time()
                member3_path = RAW / f"rebalance-{protocol}-r{round_id}-member3.jsonl"
                member3_path.write_text("", encoding="utf-8")
                proc3 = start_member(protocol, group, run_topic, 3, member3_path)
                processes.append((3, proc3))
                time.sleep(10)
            finally:
                for _, proc in processes:
                    stop_process(proc)
                producer.stop()
                producer.join(timeout=5)

            stderr_outputs = []
            for member, proc in processes:
                stderr = proc.stderr.read() if proc.stderr else ""
                if proc.returncode not in (0, 1, -15, 143, None) or "Traceback" in stderr:
                    stderr_outputs.append(f"member {member}: rc={proc.returncode}\n{stderr[-2000:]}")
            if producer.error:
                stderr_outputs.append(f"producer: {producer.error}")
            if stderr_outputs:
                raise RuntimeError("rebalance drill failed\n" + "\n".join(stderr_outputs))

            analysis = analyze_rebalance(raw_paths, join_epoch, protocol)
            round_row = {
                "protocol": protocol,
                "round": round_id,
                "joinEpoch": round(join_epoch, 3),
                "initialConsumeCounts": initial_counts,
                **analysis,
            }
            protocol_rounds.append(round_row)
            transcript.extend(
                [
                    f"{protocol} round {round_id}: revoked fraction {round_row['meanRevokedPartitionFraction']}; group consume gap baseline/post-revoke {round_row['baselineGroupConsumeGapMs']}ms/{round_row['postRevokeGroupConsumeGapMs']}ms",
                    f"  callback window mean/max {round_row['meanCallbackWindowMs']}ms/{round_row['maxCallbackWindowMs']}ms; join-to-first-revoke {round_row['meanJoinToFirstRevokeMs']}ms",
                    "",
                ]
            )
        rows.append(aggregate_rebalance_rounds(protocol, protocol_rounds))
    write_transcript("rebalance-drill.txt", transcript)
    write_csv(RESULTS / "rebalance-summary.csv", rows)
    update_experiment("rebalance", {"runs": rows})
    return rows

def parse_reassign_status(output):
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    return {
        "completed": sum(1 for line in lines if "successfully" in line.lower() or "completed" in line.lower()),
        "inProgress": sum(1 for line in lines if "in progress" in line.lower()),
        "raw": lines,
    }


def replica_assignment_for_partitions(partitions, cycle):
    assignments = []
    pairs = [(1, 2), (2, 3), (3, 1)]
    for partition in range(partitions):
        first, second = pairs[(partition + cycle) % len(pairs)]
        assignments.append(f"{first}:{second}")
    return ",".join(assignments)


def write_reassignment_json(topic, partitions, target_cycle):
    pairs = [(1, 2), (2, 3), (3, 1)]
    reassignments = []
    for partition in range(partitions):
        first, second = pairs[(partition + target_cycle) % len(pairs)]
        reassignments.append({"topic": topic, "partition": partition, "replicas": [first, second]})
    payload = {"version": 1, "partitions": reassignments}
    path = RESULTS / "raw" / "reassignment-plan.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    docker("cp", str(path), f"{BROKERS[1]}:/tmp/reassignment-plan.json")
    return path


def reassign_drill():
    """Measure client impact while replicas are reassigned under write load."""
    topic = "production-reassign-events"
    partitions = 12
    transcript = [
        "# Partition reassignment drill",
        f"{KAFKA_IMAGE}; RF=2 test topic so replicas have somewhere to move; continuous producer runs during reassignment",
        "The first pass uses no throttle; the second pass uses a 10 MB/s follower throttle when the broker accepts it.",
        "",
    ]
    rows = []
    cluster_up(clean=False)
    for label, throttle in (("unthrottled", None), ("throttled", 10_000_000)):
        create_topic(
            topic,
            partitions=partitions,
            replication_factor=2,
            configs={"min.insync.replicas": 1},
            replica_assignment=replica_assignment_for_partitions(partitions, 0),
        )
        probe = ProducerProbe(topic, f"reassign-{label}", interval=0.0005, payload_bytes=16384, compression="none")
        probe.start()
        preload_target_bytes = 96 * 1024 * 1024
        preload_deadline = time.time() + 45
        while time.time() < preload_deadline:
            acked = sum(1 for event in probe.events if event.get("type") == "delivery" and event["outcome"] == "ok")
            if acked * probe.payload_bytes >= preload_target_bytes:
                break
            time.sleep(0.2)
        preloaded_bytes = acked * probe.payload_bytes
        probe.interval = 0.02
        probe.payload_bytes = 1024
        time.sleep(3)
        reassignment_plan = write_reassignment_json(topic, partitions, 1)
        start_mono = time.monotonic()
        start_elapsed = probe.elapsed_ms()
        args = [
            "--bootstrap-server",
            BOOTSTRAP_INTERNAL,
            "--reassignment-json-file",
            "/tmp/reassignment-plan.json",
            "--execute",
        ]
        if throttle:
            args.extend(["--throttle", str(throttle)])
        proc = kafka_exec("kafka-reassign-partitions.sh", *args, check=False)
        if proc.returncode != 0 and throttle:
            transcript.append(f"throttled run: broker rejected --throttle, retrying without it: {(proc.stderr or proc.stdout).strip()[:300]}")
            proc = kafka_exec(
                "kafka-reassign-partitions.sh",
                "--bootstrap-server",
                BOOTSTRAP_INTERNAL,
                "--reassignment-json-file",
                "/tmp/reassignment-plan.json",
                "--execute",
            )
        elif proc.returncode != 0:
            raise RuntimeError(f"reassignment failed: {proc.stderr or proc.stdout}")

        deadline = time.time() + 45
        completed = False
        while time.time() < deadline:
            verify = kafka_exec(
                "kafka-reassign-partitions.sh",
                "--bootstrap-server",
                BOOTSTRAP_INTERNAL,
                "--reassignment-json-file",
                "/tmp/reassignment-plan.json",
                "--verify",
                check=False,
            )
            combined = (verify.stdout or "") + (verify.stderr or "")
            if verify.returncode == 0 and "in progress" not in combined.lower():
                completed = True
                break
            time.sleep(0.5)
        duration_ms = (time.monotonic() - start_mono) * 1000
        time.sleep(2)
        probe.stop()
        probe.join(timeout=5)
        if probe.error:
            raise RuntimeError(f"reassignment producer failed: {probe.error}")

        raw_path = RAW / f"reassignment-{label}.jsonl"
        write_jsonl(raw_path, probe.events)
        deliveries = [event for event in probe.events if event.get("type") == "delivery"]
        before = [event["latencyMs"] for event in deliveries if start_elapsed - 2000 <= event["enqueuedMs"] < start_elapsed and event["outcome"] == "ok"]
        during = [event["latencyMs"] for event in deliveries if event["enqueuedMs"] >= start_elapsed and event["outcome"] == "ok"]
        failures = [event for event in deliveries if event["enqueuedMs"] >= start_elapsed and event["outcome"] != "ok"]
        row = {
            "mode": label,
            "requestedThrottleBytesPerSec": throttle or 0,
            "preloadedBytes": preloaded_bytes,
            "durationMs": round(duration_ms, 2),
            "completedWithin45s": completed,
            "p50LatencyBeforeMs": round_or_none(percentile(before, 50)),
            "p99LatencyBeforeMs": round_or_none(percentile(before, 99)),
            "p50LatencyDuringMs": round_or_none(percentile(during, 50)),
            "p99LatencyDuringMs": round_or_none(percentile(during, 99)),
            "maxLatencyDuringMs": round_or_none(max(during) if during else None),
            "failedDeliveriesDuring": len(failures),
            "rawLog": f"results/raw/{raw_path.name}",
        }
        rows.append(row)
        transcript.append(
            f"{label}: duration {row['durationMs']}ms; p99 before/during {row['p99LatencyBeforeMs']}ms/{row['p99LatencyDuringMs']}ms; failures={row['failedDeliveriesDuring']}; completed={completed}"
        )
    write_transcript("reassignment-drill.txt", transcript)
    write_csv(RESULTS / "reassignment-summary.csv", rows)
    update_experiment("reassignment", {"runs": rows})
    return rows


def smoke_test():
    cluster_up(clean=False)
    topic = "production-smoke"
    create_topic(topic, partitions=3, replication_factor=3, configs={"min.insync.replicas": 2})
    partitions = wait_for_isr(topic, 3)
    print(f"cluster ready; {len(partitions)} partitions at full ISR")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("experiment", choices=["smoke", "failover", "durability", "rebalance", "reassignment", "quota", "controller", "core", "up", "down", "clean"])
    parser.add_argument("--failover-runs", type=int, default=1)
    args = parser.parse_args(argv)

    if args.experiment == "up":
        cluster_up(clean=False)
    elif args.experiment == "down":
        cluster_down()
    elif args.experiment == "clean":
        compose("down", "-v", "--remove-orphans", check=False)
    elif args.experiment == "smoke":
        smoke_test()
    elif args.experiment == "failover":
        failover_drill(args.failover_runs)
    elif args.experiment == "durability":
        durability_drill()
    elif args.experiment == "rebalance":
        rebalance_drill()
    elif args.experiment == "reassignment":
        reassign_drill()
    elif args.experiment == "quota":
        quota_drill()
    elif args.experiment == "controller":
        controller_drill()
    elif args.experiment == "core":
        failover_drill(args.failover_runs)
        durability_drill()
        rebalance_drill()
        reassign_drill()
        quota_drill()
        controller_drill()


if __name__ == "__main__":
    main()
