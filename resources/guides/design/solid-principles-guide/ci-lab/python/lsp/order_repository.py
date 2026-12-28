"""The repository contract every implementation must honor:
after save(order), get(order["id"]) returns that same order."""

from abc import ABC, abstractmethod


class OrderRepository(ABC):
    @abstractmethod
    def save(self, order: dict) -> None:
        ...

    @abstractmethod
    def get(self, order_id: int) -> dict | None:
        ...
