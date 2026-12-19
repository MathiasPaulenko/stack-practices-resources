"""Parser tests for the etcd partition drill."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "labs" / "etcd"))

import subprocess

import run_etcd_partition as etcd_partition
from run_etcd_partition import parse_etcdctl_get, result_status, wait_for_cluster


def test_parse_etcdctl_get_returns_value_for_key() -> None:
    output = "cap-lab/register\nmajority-v2\n"
    assert parse_etcdctl_get(output, "cap-lab/register") == "majority-v2"


def test_parse_etcdctl_get_rejects_missing_or_mismatched_key() -> None:
    assert parse_etcdctl_get("", "cap-lab/register") is None
    assert parse_etcdctl_get("other-key\nvalue\n", "cap-lab/register") is None


def test_result_status_distinguishes_success_timeout_and_error() -> None:
    assert result_status(0, "", "") == "success"
    assert result_status(124, "", "") == "timeout"
    assert result_status(1, "", "etcdserver: no leader") == "error"


def test_wait_for_cluster_probes_all_cluster_endpoints(monkeypatch) -> None:
    calls = []

    def fake_etcdctl(node: str, *args: str, **kwargs):
        calls.append(args)
        stdout = "\n".join(
            f"http://etcd{index}:2379 is healthy: successfully committed proposal"
            for index in range(1, 4)
        )
        return subprocess.CompletedProcess(args=[], returncode=0, stdout=stdout, stderr="")

    monkeypatch.setattr(etcd_partition, "etcdctl", fake_etcdctl)
    wait_for_cluster([])

    assert calls
    endpoint_args = " ".join(calls[0])
    assert "--endpoints=" in endpoint_args
    for node in ("etcd1", "etcd2", "etcd3"):
        assert node in endpoint_args
