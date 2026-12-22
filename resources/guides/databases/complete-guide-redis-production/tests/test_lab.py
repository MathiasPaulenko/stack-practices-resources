import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import cluster_drill
import redis_lab
import render_charts
import sentinel_probe


def test_resp_encoding_matches_redis_protocol():
    assert sentinel_probe.encode_command("SET", "key", "value") == (
        b"*3\r\n$3\r\nSET\r\n$3\r\nkey\r\n$5\r\nvalue\r\n"
    )


def test_sentinel_replica_readiness_requires_two_ok_links():
    healthy = (
        "name\n172.42.0.11:6379\nflags\nslave\nmaster-link-status\nok\n"
        "name\n172.42.0.12:6379\nflags\nslave\nmaster-link-status\nok\n"
    )
    stale = healthy.replace("master-link-status\nok", "master-link-status\nerr", 1)

    replicas = redis_lab.parse_sentinel_replicas(healthy)

    assert len(replicas) == 2
    assert replicas[0]["name"] == "172.42.0.11:6379"
    assert redis_lab.sentinel_replicas_ready(healthy)
    assert not redis_lab.sentinel_replicas_ready(stale)


def test_failover_analysis_counts_client_visible_window(tmp_path):
    events = [
        {"kind": "sentinel", "elapsedMs": 0, "seq": 1, "outcome": "ok", "detail": "OK", "endpoint": "old", "announcedMaster": "old"},
        {"kind": "sentinel", "elapsedMs": 100, "seq": 2, "outcome": "rejected", "detail": "timed out", "endpoint": "old", "announcedMaster": "old"},
        {"kind": "sentinel", "elapsedMs": 250, "seq": 3, "outcome": "ambiguous", "detail": "write sent", "endpoint": "old", "announcedMaster": "old"},
        {"kind": "sentinel", "elapsedMs": 400, "seq": 4, "outcome": "ok", "detail": "OK", "endpoint": "new", "announcedMaster": "new"},
        {"kind": "direct", "elapsedMs": 100, "seq": 1, "outcome": "rejected", "detail": "timed out", "endpoint": "old", "announcedMaster": "fixed"},
        {"kind": "direct", "elapsedMs": 500, "seq": 2, "outcome": "rejected", "detail": "timed out", "endpoint": "old", "announcedMaster": "fixed"},
    ]
    path = tmp_path / "events.jsonl"
    path.write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")

    row = redis_lab.analyze_failover_log(path, 1000, 1)

    assert row["outageMs"] == 300
    assert row["writesRejected"] == 1
    assert row["writesAmbiguous"] == 1
    assert row["directFailuresAfterKill"] == 2
    assert row["directAttemptsAfterKill"] == 2
    assert row["promotedMaster"] == "new"


def test_memory_shapes_grow_and_stay_flat():
    small = redis_lab.make_object("small", 7)
    medium = redis_lab.make_object("medium", 7)
    large = redis_lab.make_object("large", 7)

    assert len(small) < len(medium) < len(large)
    assert all(not isinstance(value, (dict, list)) for value in large.values())


def test_cluster_nodes_parser_extracts_roles_and_slots():
    output = (
        "a 172.43.0.11:6379@16379 myself,master - 0 1 1 connected 0-5460\n"
        "b 172.43.0.15:6379@16379 slave a 0 1 1 connected\n"
    )

    nodes = cluster_drill.parse_nodes(output)

    assert nodes["a"]["slots"] == [(0, 5460)]
    assert nodes["a"]["index"] == 1
    assert nodes["b"]["masterId"] == "a"
    assert "slave" in nodes["b"]["flags"]


def test_render_failover_writes_accessible_svg(tmp_path, monkeypatch):
    monkeypatch.setattr(render_charts, "RESULTS", tmp_path)
    data = {
        "methodology": {"measuredAt": "2026-12-22"},
        "experiments": {
            "failover": {
                "runs": [
                    {"downAfterMs": 1000, "outageMs": 2200, "writesRejected": 8},
                    {"downAfterMs": 1000, "outageMs": 2400, "writesRejected": 9},
                ]
            }
        },
    }

    render_charts.render_failover(data, "en", mobile=False)
    output = tmp_path / "redis-sentinel-failover.svg"

    assert output.exists()
    content = output.read_text(encoding="utf-8")
    assert content.startswith("<svg")
    assert "aria-label" in content
    assert "mean 2.30s" in content
