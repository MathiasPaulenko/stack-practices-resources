"""One contract test suite, run against every implementation.
LSP is exactly this: substitutability verified against the contract,
not against the type hierarchy."""

import pytest

from memory_repository import InMemoryOrderRepository
from read_only_repository import ReadOnlyReplicaRepository

IMPLEMENTATIONS = [InMemoryOrderRepository, ReadOnlyReplicaRepository]


@pytest.mark.parametrize("implementation", IMPLEMENTATIONS)
def test_saved_order_is_retrievable(implementation):
    repo = implementation()
    repo.save({"id": 1, "customer": "Ada", "total": 180.0})
    assert repo.get(1) == {"id": 1, "customer": "Ada", "total": 180.0}


@pytest.mark.parametrize("implementation", IMPLEMENTATIONS)
def test_unknown_order_returns_none(implementation):
    repo = implementation()
    assert repo.get(999) is None
