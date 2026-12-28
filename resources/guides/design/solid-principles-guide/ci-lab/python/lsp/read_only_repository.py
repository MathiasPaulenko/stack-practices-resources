"""LSP violation: a read-only replica exposed behind the same abstraction.
It imports cleanly, passes isinstance checks and type annotations — and
breaks the parent contract the first time a caller saves through it."""

from order_repository import OrderRepository


class ReadOnlyReplicaRepository(OrderRepository):
    def __init__(self, seed: dict[int, dict] | None = None):
        self.store = dict(seed or {})

    def save(self, order: dict) -> None:
        raise RuntimeError("replica is read-only")

    def get(self, order_id: int) -> dict | None:
        return self.store.get(order_id)
