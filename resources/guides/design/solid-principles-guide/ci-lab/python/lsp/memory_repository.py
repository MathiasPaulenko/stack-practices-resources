"""Compliant implementation: what you save is what you get."""

from order_repository import OrderRepository


class InMemoryOrderRepository(OrderRepository):
    def __init__(self):
        self.store: dict[int, dict] = {}

    def save(self, order: dict) -> None:
        self.store[order["id"]] = dict(order)

    def get(self, order_id: int) -> dict | None:
        return self.store.get(order_id)
