"""The notifier port: what checkout needs, not how any channel works."""

from abc import ABC, abstractmethod

from smtp_client import SmtpClient


class Notifier(ABC):
    @abstractmethod
    def send_confirmation(self, customer: dict, total: float) -> None:
        ...


class EmailNotifier(Notifier):
    def __init__(self, smtp: SmtpClient):
        self.smtp = smtp

    def send_confirmation(self, customer: dict, total: float) -> None:
        self.smtp.send(customer["email"], f"Order confirmed: {total}")
