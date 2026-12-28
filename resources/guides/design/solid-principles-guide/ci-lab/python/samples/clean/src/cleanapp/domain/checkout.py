"""Clean: the domain depends only on the abstraction."""

from cleanapp.ports.notifier import Notifier


def checkout(notifier: Notifier, customer_email: str, total: float) -> None:
    notifier.send_confirmation(customer_email, total)
