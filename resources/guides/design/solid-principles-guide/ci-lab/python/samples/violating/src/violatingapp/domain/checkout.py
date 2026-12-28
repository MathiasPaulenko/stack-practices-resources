"""DIP violation: the domain reaches down into infrastructure."""

from violatingapp.infra.smtp import send_email


def checkout(customer_email: str, total: float) -> None:
    send_email(customer_email, f"Order confirmed: {total}")
