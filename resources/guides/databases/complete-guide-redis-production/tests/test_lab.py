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


def test_render_failover_timeline_uses_raw_log_events(tmp_path, monkeypatch):
    monkeypatch.setattr(render_charts, "RESULTS", tmp_path)
    raw_dir = tmp_path / "raw"
    raw_dir.mkdir()
    events = [
        {"kind": "sentinel", "elapsedMs": 51, "seq": 1, "outcome": "ok", "detail": "OK", "endpoint": "old", "announcedMaster": "old"},
        {"kind": "sentinel", "elapsedMs": 2153, "seq": 2, "outcome": "ambiguous", "detail": "write sent", "endpoint": "old", "announcedMaster": "old"},
        {"kind": "sentinel", "elapsedMs": 2303, "seq": 3, "outcome": "rejected", "detail": "timed out", "endpoint": "old", "announcedMaster": "old"},
        {"kind": "sentinel", "elapsedMs": 4569, "seq": 4, "outcome": "ok", "detail": "OK", "endpoint": "new", "announcedMaster": "new"},
        {"kind": "direct", "elapsedMs": 52, "seq": 1, "outcome": "ok", "detail": "OK", "endpoint": "old", "announcedMaster": "fixed"},
        {"kind": "direct", "elapsedMs": 2453, "seq": 2, "outcome": "rejected", "detail": "timed out", "endpoint": "old", "announcedMaster": "fixed"},
        {"kind": "direct", "elapsedMs": 4000, "seq": 3, "outcome": "rejected", "detail": "timed out", "endpoint": "old", "announcedMaster": "fixed"},
    ]
    (raw_dir / "failover-1000-run2.jsonl").write_text(
        "".join(json.dumps(event) + "\n" for event in events),
        encoding="utf-8",
    )
    data = {
        "methodology": {"measuredAt": "2026-12-22"},
        "experiments": {
            "failover": {
                "runs": [
                    {
                        "downAfterMs": 1000,
                        "run": 2,
                        "writesAmbiguous": 1,
                        "rawLog": "results/raw/failover-1000-run2.jsonl",
                    }
                ]
            }
        },
    }

    render_charts.render_failover_timeline(data, "en", mobile=False)
    output = tmp_path / "redis-failover-client-timeline.svg"

    assert output.exists()
    content = output.read_text(encoding="utf-8")
    assert "failover-1000-run2.jsonl" in content
    assert "Sentinel-aware: 2.42s outage" in content
    assert "Fixed primary: 2/2 writes failed" in content


def test_render_persistence_survival_shows_rdb_snapshot_boundary(tmp_path, monkeypatch):
    monkeypatch.setattr(render_charts, "RESULTS", tmp_path)
    rows = []
    for mode, first_missing, survived in (("none", 0, 0), ("rdb", 50, 50), ("aof", None, 100), ("rdb-aof", None, 100)):
        rows.append({
            "mode": mode,
            "run": 1,
            "writes": 100,
            "survived": survived,
            "lost": 100 - survived,
            "lossPct": 100 - survived,
            "firstMissing": first_missing,
        })
    data = {
        "methodology": {"measuredAt": "2026-12-22"},
        "experiments": {"persistence": rows},
    }

    render_charts.render_persistence_survival(data, "en", mobile=False)
    output = tmp_path / "redis-persistence-survival.svg"

    assert output.exists()
    content = output.read_text(encoding="utf-8")
    assert "snapshot boundary at write 50" in content
    assert "50/100 survived" in content


def test_raw_persistence_write_survival_matches_summary():
    root = Path(__file__).resolve().parents[1]
    data = json.loads((root / "results" / "redis-production-measurements.json").read_text(encoding="utf-8"))

    for row in data["experiments"]["persistence"]:
        raw_path = root / row["rawLog"]
        records = [json.loads(line) for line in raw_path.read_text(encoding="utf-8").splitlines()]
        missing = [record["writeIndex"] for record in records if not record["survived"]]

        assert len(records) == row["writes"]
        assert sum(1 for record in records if record["survived"]) == row["survived"]
        assert (missing[0] if missing else None) == row["firstMissing"]
        assert all(record["mode"] == row["mode"] and record["run"] == row["run"] for record in records)


def test_persistence_survival_map_reads_raw_log(tmp_path, monkeypatch):
    monkeypatch.setattr(render_charts, "ROOT", tmp_path)
    raw_path = tmp_path / "results" / "raw" / "persistence-rdb-run1.jsonl"
    raw_path.parent.mkdir(parents=True)
    raw_path.write_text(
        json.dumps({"writeIndex": 0, "survived": True}) + "\n"
        + json.dumps({"writeIndex": 1, "survived": False}) + "\n",
        encoding="utf-8",
    )

    assert render_charts.persistence_survival_map({"rawLog": "results/raw/persistence-rdb-run1.jsonl"}) == {0: True, 1: False}
