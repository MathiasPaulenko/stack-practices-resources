"""Low-level email transport. In production this talks to an SMTP server;
here it prints so the lab can observe and count sends."""


class SmtpClient:
    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def send(self, to: str, subject: str) -> None:
        self.sent.append((to, subject))
        print(f"SMTP -> {to}: {subject}")
