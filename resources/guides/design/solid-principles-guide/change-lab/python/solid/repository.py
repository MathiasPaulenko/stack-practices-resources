"""The repository port: checkout knows orders are stored, not where."""

from abc import ABC, abstractmethod

from order_database import OrderDatabase


class OrderRepository(ABC):
    @abstractmethod
    def save(self, order: dict) -> None:
        ...


class SqlOrderRepository(OrderRepository):
    def __init__(self, db: OrderDatabase):
        self.db = db

    def save(self, order: dict) -> None:
        self.db.insert(order)
