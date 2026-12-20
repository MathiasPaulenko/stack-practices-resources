"""Table-driven variant of the order lifecycle."""

TRANSITIONS = {
    ("pending", "pay"): ("paid", "Processing payment..."),
    ("pending", "cancel"): ("cancelled", "Order cancelled"),
    ("paid", "ship"): ("shipped", "Shipping order..."),
    ("paid", "cancel"): ("cancelled", "Issuing refund..."),
}


class InvalidTransition(Exception):
    """Raised when an event is not legal in the current state."""


class TableOrder:
    def __init__(self, state_name: str = "pending") -> None:
        self.state_name = state_name

    def fire(self, event: str) -> None:
        key = (self.state_name, event)
        if key not in TRANSITIONS:
            raise InvalidTransition(f"{event} not allowed in {self.state_name}")
        self.state_name, effect = TRANSITIONS[key]
        print(effect)

    def pay(self) -> None:
        self.fire("pay")

    def ship(self) -> None:
        self.fire("ship")

    def cancel(self) -> None:
        self.fire("cancel")


def run_demo() -> None:
    order = TableOrder()
    order.pay()
    order.ship()
    try:
        order.cancel()
    except InvalidTransition as exc:
        print("Rejected:", exc)


if __name__ == "__main__":
    run_demo()
