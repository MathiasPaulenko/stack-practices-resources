"""Infrastructure adapts the port, and points upward — never the reverse."""

from cleanapp.ports.notifier import Notifier


class SmtpNotifier(Notifier):
    def send_confirmation(self, to: str, total: float) -> None:
        print(f"SMTP -> {to}: Order confirmed: {total}")
