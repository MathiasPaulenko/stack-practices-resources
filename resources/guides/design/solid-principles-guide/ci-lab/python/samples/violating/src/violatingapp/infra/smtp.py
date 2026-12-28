"""Concrete low-level transport."""


def send_email(to: str, subject: str) -> None:
    print(f"SMTP -> {to}: {subject}")
