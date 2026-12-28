"""Low-level SMS transport, shared by both variants."""


class SmsGateway:
    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def send(self, to: str, message: str) -> None:
        self.sent.append((to, message))
        print(f"SMS -> {to}: {message}")
