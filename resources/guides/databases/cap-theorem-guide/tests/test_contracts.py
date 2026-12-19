"""Contract artifact tests."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "contracts"

REQUIRED_FIELDS = {
    "contract_version",
    "operation",
    "reads",
    "writes",
    "conflicts",
    "partition",
    "minimum_guarantee",
    "implementation",
    "verification",
}


def load_contract(name: str) -> dict:
    return yaml.safe_load((CONTRACTS / name).read_text(encoding="utf-8"))


def test_blank_contract_has_the_required_decision_fields() -> None:
    contract = load_contract("consistency-contract.blank.yml")
    assert REQUIRED_FIELDS.issubset(contract)
    assert contract["contract_version"] == 1
    for field in REQUIRED_FIELDS - {"contract_version"}:
        assert field in contract


def test_filled_examples_cover_contrasting_operations() -> None:
    names = [
        "payment-ledger.example.yml",
        "inventory-reserve.example.yml",
        "notification-feed.example.yml",
        "session-cart.example.yml",
        "feature-flag.example.yml",
    ]
    contracts = [load_contract(name) for name in names]
    assert len(contracts) == 5
    assert all(REQUIRED_FIELDS.issubset(contract) for contract in contracts)

    partition_behaviors = {contract["partition"]["behavior"] for contract in contracts}
    assert "reject-write" in partition_behaviors
    assert "accept-and-reconcile" in partition_behaviors

    implementations = {contract["implementation"]["system"] for contract in contracts}
    assert {"postgresql", "etcd", "cassandra"}.issubset(implementations)


def test_lab_verified_examples_point_to_existing_evidence_files() -> None:
    for name in ["feature-flag.example.yml", "inventory-reserve.example.yml", "notification-feed.example.yml"]:
        verification = load_contract(name)["verification"]
        evidence = verification["evidence"]
        assert evidence, f"{name} has no evidence reference"
        assert (ROOT / evidence).exists(), f"{name} references missing {evidence}"
        assert verification["drill"].startswith("labs/")
