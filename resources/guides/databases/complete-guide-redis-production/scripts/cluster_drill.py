#!/usr/bin/env python3
"""Redis Cluster slot-availability drill for the production guide."""

import json
import subprocess
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
TRANSCRIPTS = RESULTS / "transcripts"
RESULTS_JSON = RESULTS / "redis-production-measurements.json"
REDIS_IMAGE = "redis:8.2.0"
NETWORK = "redis-prod-cluster-net"
SUBNET = "172.43.0.0/24"
NODE_COUNT = 6


def run(cmd, check=True, timeout=15):
    proc = subprocess.run(
        [str(part) for part in cmd],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        timeout=timeout,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(f"command failed: {' '.join(map(str, cmd))}\nstdout: {proc.stdout}\nstderr: {proc.stderr}")
    return proc


def docker(*args, check=True, timeout=15):
    return run(["docker", *args], check=check, timeout=timeout)


def node_name(index):
    return f"redis-prod-cluster-{index}"


def node_ip(index):
    return f"172.43.0.{10 + index}"


def cleanup(transcript=None):
    for index in range(1, NODE_COUNT + 1):
        docker("rm", "-f", node_name(index), check=False)
    docker("network", "rm", NETWORK, check=False)


def setup_cluster():
    docker("network", "inspect", NETWORK, check=False)
    if run(["docker", "network", "inspect", NETWORK], check=False).returncode != 0:
        docker("network", "create", "--subnet", SUBNET, NETWORK)
    for index in range(1, NODE_COUNT + 1):
        docker(
            "run", "-d", "--name", node_name(index), "--network", NETWORK, "--ip", node_ip(index),
            REDIS_IMAGE, "sh", "-c",
            f'exec redis-server --port 6379 --cluster-enabled yes --cluster-config-file nodes.conf '
            f'--cluster-node-timeout 2000 --appendonly no --save "" '
            f'--cluster-announce-ip {node_ip(index)} --cluster-announce-port 6379 --cluster-announce-bus-port 16379'
        )
    deadline = time.time() + 20
    while time.time() < deadline:
        ready = 0
        for index in range(1, NODE_COUNT + 1):
            proc = docker("exec", node_name(index), "redis-cli", "PING", check=False)
            if "PONG" in proc.stdout:
                ready += 1
        if ready == NODE_COUNT:
            break
        time.sleep(0.3)
    else:
        raise RuntimeError("cluster nodes did not become ready")

    endpoints = " ".join(f"{node_ip(index)}:6379" for index in range(1, NODE_COUNT + 1))
    create = docker(
        "exec", node_name(1), "sh", "-c",
        f"echo yes | redis-cli --cluster create {endpoints} --cluster-replicas 1",
        timeout=30,
    )
    deadline = time.time() + 30
    while time.time() < deadline:
        info = docker("exec", node_name(1), "redis-cli", "CLUSTER", "INFO").stdout
        nodes = cluster_nodes()
        slotted_masters = [node for node in nodes.values() if "master" in node["flags"] and node["slots"]]
        replicas = [node for node in nodes.values() if "slave" in node["flags"]]
        if "cluster_state:ok" in info and len(slotted_masters) == 3 and len(replicas) == 3:
            wait_for_replica_catchup(nodes)
            return create.stdout.strip()
        time.sleep(0.4)
    raise RuntimeError("Redis Cluster did not reach cluster_state:ok with three slotted masters and three replicas")


def parse_nodes(output):
    nodes = {}
    for line in output.splitlines():
        parts = line.split()
        if len(parts) < 8:
            continue
        node_id, endpoint, flags_raw, master_id = parts[0], parts[1], parts[2], parts[3]
        flags = set(flags_raw.split(","))
        slots = []
        for token in parts[8:]:
            if token.startswith("["):
                continue
            if "-" in token:
                start, end = token.split("-", 1)
                slots.append((int(start), int(end)))
            elif token.isdigit():
                slots.append((int(token), int(token)))
        ip = endpoint.split(":", 1)[0]
        index = int(ip.rsplit(".", 1)[1]) - 10
        nodes[node_id] = {
            "id": node_id,
            "endpoint": endpoint,
            "ip": ip,
            "index": index,
            "flags": flags,
            "masterId": master_id,
            "slots": slots,
        }
    return nodes


def cluster_nodes(index=1):
    output = docker("exec", node_name(index), "redis-cli", "CLUSTER", "NODES").stdout
    return parse_nodes(output)


def slot_in_ranges(slot, ranges):
    return any(start <= slot <= end for start, end in ranges)


def keyslot(client_index, key):
    output = docker("exec", node_name(client_index), "redis-cli", "CLUSTER", "KEYSLOT", key).stdout.strip()
    return int(output)


def redis_cli_cluster(client_index, *args, timeout=8):
    return docker("exec", node_name(client_index), "redis-cli", "-c", *args, check=False, timeout=timeout)


def wait_for_replica_catchup(nodes, timeout=30):
    replicas = [node for node in nodes.values() if "slave" in node["flags"]]
    deadline = time.time() + timeout
    while time.time() < deadline:
        online = 0
        for replica in replicas:
            info = docker("exec", node_name(replica["index"]), "redis-cli", "INFO", "replication", check=False).stdout
            if "master_link_status:up" in info:
                online += 1
        if replicas and online == len(replicas):
            return
        time.sleep(0.4)
    raise RuntimeError("cluster replicas did not finish initial synchronization")


def choose_key(client_index, ranges):
    for index in range(20000):
        key = f"probe:{{{index}}}"
        slot = keyslot(client_index, key)
        if slot_in_ranges(slot, ranges):
            return key, slot
    raise RuntimeError("could not find a key in the victim slot range")


def write_central(row):
    if RESULTS_JSON.exists():
        data = json.loads(RESULTS_JSON.read_text(encoding="utf-8"))
    else:
        data = {
            "methodology": {
                "measuredAt": date.today().isoformat(),
                "redisImage": REDIS_IMAGE,
                "environment": "Docker Desktop on Windows; values are reproducible orders of magnitude, not production SLOs",
            },
            "experiments": {},
        }
    data.setdefault("experiments", {})["cluster"] = row
    RESULTS.mkdir(parents=True, exist_ok=True)
    RESULTS_JSON.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main():
    transcript = ["# Redis Cluster slot-availability drill", "3 masters + 3 replicas, cluster-node-timeout 2000ms", ""]
    cleanup()
    try:
        create_output = setup_cluster()
        transcript.append("cluster create: " + " | ".join(create_output.splitlines()[-3:]))
        nodes = cluster_nodes()
        masters = [node for node in nodes.values() if "master" in node["flags"] and node["slots"]]
        victim = sorted(masters, key=lambda node: node["slots"][0][0])[0]
        replicas = [node for node in nodes.values() if node["masterId"] == victim["id"]]
        if not replicas:
            raise RuntimeError("chosen master has no replica")
        replica = replicas[0]
        victim_pair = {victim["index"], replica["index"]}
        client_index = next(index for index in range(1, NODE_COUNT + 1) if index not in victim_pair)
        key, slot = choose_key(client_index, victim["slots"])
        seed = redis_cli_cluster(client_index, "SET", key, "before")
        transcript.append(
            f"victim master={node_name(victim['index'])} replica={node_name(replica['index'])} "
            f"slot={slot} key={key} seed={seed.stdout.strip() or seed.stderr.strip()}"
        )

        kill_started = time.monotonic()
        docker("kill", node_name(victim["index"]))
        promoted = False
        promotion_seconds = None
        while time.monotonic() - kill_started < 12:
            try:
                current = cluster_nodes(client_index)
                replica_now = current.get(replica["id"])
                if replica_now and "master" in replica_now["flags"]:
                    promoted = True
                    promotion_seconds = time.monotonic() - kill_started
                    break
            except Exception:
                pass
            time.sleep(0.2)
        if not promoted:
            raise RuntimeError("replica was not promoted within 12 seconds")

        after_promotion = redis_cli_cluster(client_index, "SET", key, "after-promotion")
        promotion_write_output = (after_promotion.stdout + after_promotion.stderr).strip().replace("\n", " | ")
        transcript.append(
            f"killed master; replica promoted after {promotion_seconds:.2f}s; "
            f"write after promotion: {promotion_write_output}"
        )

        docker("kill", node_name(replica["index"]))
        time.sleep(3.5)
        info = docker("exec", node_name(client_index), "redis-cli", "CLUSTER", "INFO", check=False).stdout
        state = next((line.split(":", 1)[1] for line in info.splitlines() if line.startswith("cluster_state:")), "unknown")
        after_pair_loss = redis_cli_cluster(client_index, "SET", key, "after-pair-loss")
        pair_loss_output = (after_pair_loss.stdout + after_pair_loss.stderr).strip().replace("\n", " | ")
        transcript.append(f"killed promoted replica too; cluster_state={state}; write result: {pair_loss_output}")

        row = {
            "topology": "3 masters + 3 replicas",
            "clusterNodeTimeoutMs": 2000,
            "victimMasterContainer": node_name(victim["index"]),
            "replicaContainer": node_name(replica["index"]),
            "slot": slot,
            "key": key,
            "promotionSeconds": round(promotion_seconds, 2),
            "writeAfterPromotion": promotion_write_output,
            "clusterStateAfterMasterReplicaLoss": state,
            "writeAfterMasterReplicaLoss": pair_loss_output,
        }
        write_central(row)
    finally:
        cleanup()
    TRANSCRIPTS.mkdir(parents=True, exist_ok=True)
    (TRANSCRIPTS / "cluster-drill.txt").write_text("\n".join(transcript).rstrip() + "\n", encoding="utf-8")
    print("cluster drill complete")


if __name__ == "__main__":
    main()
