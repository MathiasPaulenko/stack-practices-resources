"""Parser tests for the Cassandra partition drill."""

from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "labs" / "cassandra"))

import yaml

import run_cassandra_partition as cassandra_partition
from run_cassandra_partition import parse_cqlsh_single_value, result_status, with_consistency


def test_parse_cqlsh_single_value_reads_the_first_data_row() -> None:
    output = """
 id   | value
------+----------------
 cap  | minority-write

(1 rows)
"""
    assert parse_cqlsh_single_value(output) == "minority-write"


def test_parse_cqlsh_single_value_returns_none_without_rows() -> None:
    output = """
 id   | value
------+----------------

(0 rows)
"""
    assert parse_cqlsh_single_value(output) is None


def test_parse_cqlsh_single_value_reads_a_one_column_result() -> None:
    output = """
 value
---------------
 minority-write

(1 rows)
"""
    assert parse_cqlsh_single_value(output) == "minority-write"


def test_with_consistency_prefixes_cql_for_cqlsh() -> None:
    cql = with_consistency("QUORUM", "SELECT value FROM caplab.partition_register WHERE id='cap';")
    assert cql.startswith("CONSISTENCY QUORUM;")
    assert "partition_register" in cql


def test_result_status_detects_cqlsh_errors_even_when_shell_exit_is_zero() -> None:
    stderr = '<Error from server: code=1000 [Unavailable exception] message="Cannot achieve consistency level QUORUM">'
    assert result_status(0, "", stderr) == "unavailable"


def test_compose_staggers_cassandra_bootstraps_to_avoid_token_collision() -> None:
    compose = yaml.safe_load((ROOT / "labs" / "cassandra" / "docker-compose.yml").read_text(encoding="utf-8"))
    dependencies = compose["services"]["cassandra3"]["depends_on"]
    assert "cassandra2" in dependencies
    assert dependencies["cassandra2"]["condition"] == "service_healthy"


def test_status_state_counts_reads_nodetool_states() -> None:
    assert hasattr(cassandra_partition, "status_state_counts")
    output = """
Datacenter: dc1
===============
Status=Up/Down
|/ State=Normal/Leaving/Joining/Moving
--  Address     Load
UN  172.31.0.2  119 KiB
DN  172.31.0.3  119 KiB
DN  172.31.0.4  119 KiB
"""
    assert cassandra_partition.status_state_counts(output) == {"UN": 1, "DN": 2}


def test_wait_for_partition_detection_polls_until_two_peers_are_down(monkeypatch) -> None:
    assert hasattr(cassandra_partition, "wait_for_partition_detection")
    outputs = [
        "UN  172.31.0.2\nUN  172.31.0.3\nUN  172.31.0.4\n",
        "UN  172.31.0.2\nDN  172.31.0.3\nDN  172.31.0.4\n",
    ]
    calls = []

    def fake_run_command(args, **kwargs):
        calls.append(args)
        stdout = outputs[min(len(calls) - 1, 1)]
        return subprocess.CompletedProcess(args=args, returncode=0, stdout=stdout, stderr="")

    monkeypatch.setattr(cassandra_partition, "run_command", fake_run_command)
    monkeypatch.setattr(cassandra_partition.time, "sleep", lambda _: None)
    cassandra_partition.wait_for_partition_detection("cap-cassandra3", [])

    assert len(calls) == 2
    assert calls[0][:3] == ["docker", "exec", "cap-cassandra3"]
