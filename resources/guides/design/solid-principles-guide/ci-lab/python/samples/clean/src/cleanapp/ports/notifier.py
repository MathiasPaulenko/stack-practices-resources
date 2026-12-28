"""The port lives in the domain side: checkout states what it needs."""

from abc import ABC, abstractmethod


class Notifier(ABC):
    @abstractmethod
    def send_confirmation(self, to: str, total: float) -> None:
        ...
