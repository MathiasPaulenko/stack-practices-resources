import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import capacity_plan
import kafka_lab
import render_charts

ROOT = Path(__file__).resolve().parents[1]


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def measurements():
    return json.loads((ROOT / "results" / "kafka-production-measurements.json").read_text(encoding="utf-8"))


def test_topic_describe_parser_extracts_leader_replicas_and_isr():
    output = (
        "Topic: orders\tPartition: 0\tLeader: 2\tReplicas: 2,1,3\tIsr: 2,1\n"
        "Topic: orders\tPartition: 1\tLeader: -1\tReplicas: 3,1\tIsr: 3\n"
    )

    rows = kafka_lab.parse_topic_describe(output)

    assert rows[0] == {"leader": 2, "replicas": [2, 1, 3], "isr": [2, 1]}
    assert rows[1]["leader"] == -1
    assert rows[1]["isr"] == [3]


def test_failover_analysis_separates_baseline_inflight_and_impact_writes():
    events = [
        {"type": "delivery", "seq": 1, "partition": 0, "enqueuedMs": 10, "elapsedMs": 40, "latencyMs": 30, "outcome": "ok"},
        {"type": "delivery", "seq": 2, "partition": 0, "enqueuedMs": 90, "elapsedMs": 150, "latencyMs": 60, "outcome": "ok"},
        {"type": "delivery", "seq": 3, "partition": 0, "enqueuedMs": 110, "elapsedMs": 400, "latencyMs": 290, "outcome": "ok"},
        {"type": "delivery", "seq": 4, "partition": 1, "enqueuedMs": 110, "elapsedMs": 135, "latencyMs": 25, "outcome": "ok"},
    ]

    row = kafka_lab.analyze_failover_events(events, kill_ms=100, affected_partitions={0})

    assert row["writesBeforeKill"] == 1
    assert row["inflightAtKill"] == 1
    assert row["writesAfterKill"] == 2
    assert row["writesInImpactWindow"] == 3
    assert row["firstAckOnAffectedPartitionMs"] == 50
    assert row["failuresAfterKill"] == 0


def test_group_consume_gap_includes_boundary_events():
    times = [0.90, 0.98, 1.90, 2.20]

    assert round(kafka_lab.longest_consume_gap_in_window(times, 1.0, 2.0), 2) == 920.0


def test_running_broker_skips_exited_containers(monkeypatch):
    class Proc:
        def __init__(self, running):
            self.returncode = 0
            self.stdout = f"{running}\n"
            self.stderr = ""

    states = {
        "kafka-prod-lab-1": "false",
        "kafka-prod-lab-2": "true",
        "kafka-prod-lab-3": "true",
    }

    def fake_docker(*args, check=True):
        return Proc(states[args[-1]])

    monkeypatch.setattr(kafka_lab, "docker", fake_docker)

    assert kafka_lab.running_broker() == 2


def test_wait_for_replacement_leader_queries_a_running_broker(monkeypatch):
    calls = []

    def fake_describe(topic, broker=1):
        calls.append(broker)
        return "Topic: orders	Partition: 0	Leader: 2	Replicas: 1,2	Isr: 2\n"

    monkeypatch.setattr(kafka_lab, "running_broker", lambda: 2)
    monkeypatch.setattr(kafka_lab, "describe_topic", fake_describe)

    row = kafka_lab.wait_for_replacement_leader("orders", 0, dead_broker=1, timeout=0.1)

    assert row["leader"] == 2
    assert calls == [2]


def test_assignment_state_tracks_eager_replacement_and_incremental_mutation():
    events = [
        {"type": "assign", "epoch": 1, "partitions": [{"partition": 0}, {"partition": 1}]},
        {"type": "revoke", "epoch": 2, "partitions": [{"partition": 1}]},
        {"type": "assign", "epoch": 3, "partitions": []},
    ]

    assert kafka_lab.assignment_state(events, "consumer") == {0}
    assert kafka_lab.assignment_state(events, "classic") == set()


def test_capacity_calculation_writes_stable_results():
    result = capacity_plan.calculate(capacity_plan.DEFAULTS)

    assert result["compressedWriteMiBPerSec"] == 6.01
    assert result["perBrokerGiB"] == 2421.89
    assert result["retainedWithHeadroomGiB"] > result["retainedWithOverheadGiB"]


def test_checked_in_durability_result_matches_raw_logs():
    data = measurements()
    rows = {row["scenario"]: row for row in data["experiments"]["durabilityAcks"]["runs"]}

    assert rows["acks1"]["silentlyLostAcked"] == 20
    assert rows["acksall-minisr2"]["silentlyLostAcked"] == 0
    assert rows["acksall-minisr2"]["ambiguousLost"] == 20

    for row in rows.values():
        records = read_jsonl(ROOT / row["rawLog"])
        critical = [record for record in records if record["type"] == "criticalDelivery"]
        consumed_critical = [
            record["payload"]["seq"]
            for record in records
            if record["type"] == "consumed" and str(record["payload"].get("kind", "")).endswith("critical")
        ]
        assert sum(1 for record in critical if record["outcome"] == "ok") == row["criticalAcked"]
        assert len(consumed_critical) == row["criticalSurvived"]


def test_checked_in_rebalance_result_shows_incremental_revocation_difference():
    data = measurements()
    rows = {row["protocol"]: row for row in data["experiments"]["rebalance"]["runs"]}

    assert rows["classic"]["meanRevokedPartitionFraction"] == 1.0
    assert rows["consumer"]["meanRevokedPartitionFraction"] < 0.5
    assert rows["classic"]["meanPostRevokeGroupConsumeGapMs"] > rows["consumer"]["meanPostRevokeGroupConsumeGapMs"]
    assert rows["classic"]["meanPostRevokeGroupConsumeGapMs"] > rows["classic"]["meanBaselineGroupConsumeGapMs"] * 2


def test_render_failover_writes_accessible_svg(tmp_path, monkeypatch):
    monkeypatch.setattr(render_charts, "RESULTS", tmp_path)
    monkeypatch.setattr(render_charts, "ROOT", tmp_path)
    raw_dir = tmp_path / "results" / "raw"
    raw_dir.mkdir(parents=True)
    events = [
        {"type": "delivery", "seq": 1, "partition": 0, "enqueuedMs": 10, "elapsedMs": 40, "latencyMs": 30, "outcome": "ok"},
        {"type": "delivery", "seq": 2, "partition": 0, "enqueuedMs": 90, "elapsedMs": 350, "latencyMs": 260, "outcome": "ok"},
        {"type": "delivery", "seq": 3, "partition": 1, "enqueuedMs": 100, "elapsedMs": 130, "latencyMs": 30, "outcome": "ok"},
    ]
    (raw_dir / "broker-failover-run1.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events),
        encoding="utf-8",
    )
    data = {
        "methodology": {"measuredAt": "2026-12-23"},
        "experiments": {
            "brokerFailover": {
                "runs": [
                    {
                        "killMs": 100,
                        "affectedPartitions": [0],
                        "rawLog": "results/raw/broker-failover-run1.jsonl",
                    }
                ]
            }
        },
    }

    render_charts.render_failover(data, "en", mobile=False)
    output = tmp_path / "kafka-broker-failover.svg"

    assert output.exists()
    content = output.read_text(encoding="utf-8")
    assert content.startswith("<svg")
    assert "aria-label" in content
    assert "broker kill" in content


def test_render_rebalance_writes_accessible_svg(tmp_path, monkeypatch):
    monkeypatch.setattr(render_charts, "RESULTS", tmp_path)
    data = {
        "methodology": {"measuredAt": "2026-12-23"},
        "experiments": {
            "rebalance": {
                "runs": [
                    {"protocol": "classic", "meanRevokedPartitionFraction": 1.0, "meanPostRevokeGroupConsumeGapMs": 126.0},
                    {"protocol": "consumer", "meanRevokedPartitionFraction": 0.33, "meanPostRevokeGroupConsumeGapMs": 30.0},
                ]
            }
        },
    }

    render_charts.render_rebalance(data, "es", mobile=True)
    output = tmp_path / "kafka-rebalance-pause-mobile.es.svg"

    assert output.exists()
    content = output.read_text(encoding="utf-8")
    assert "particiones revocadas" in content
    assert "100%" in content


def test_checked_in_security_verification_has_positive_and_negative_acl_evidence():
    data = measurements()
    experiment = data["experiments"]["securityVerification"]
    rows = experiment["checks"]

    assert experiment["mode"].startswith("single-node SASL_PLAINTEXT")
    assert len(rows) >= 7
    assert all(row["passed"] for row in rows)
    assert any("invalid credential" in row["check"] for row in rows)
    assert any("authorized write after ACL" in row["check"] for row in rows)
    assert (ROOT / "results" / "transcripts" / "security-verification.txt").exists()


def test_security_compose_uses_generated_runtime_credentials_only():
    compose = (ROOT / "security" / "docker-compose.yml").read_text(encoding="utf-8")
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")

    assert "CONTROLLER:SASL_PLAINTEXT" in compose
    assert "password=" not in compose
    assert "security/runtime/" in gitignore
