"""Runnable State pattern example for an order lifecycle."""

from abc import ABC


class InvalidTransition(Exception):
    """Raised when an event is not legal in the current state."""


class OrderState(ABC):
    name = "unknown"

    def pay(self, order: "Order") -> None:
        self._reject("pay")

    def ship(self, order: "Order") -> None:
        self._reject("ship")

    def cancel(self, order: "Order") -> None:
        self._reject("cancel")

    def _reject(self, event: str) -> None:
        raise InvalidTransition(f"{event} not allowed in {self.name}")


class PendingState(OrderState):
    name = "pending"

    def pay(self, order: "Order") -> None:
        print("Processing payment...")
        order._transition_to(PaidState())

    def cancel(self, order: "Order") -> None:
        print("Order cancelled")
        order._transition_to(CancelledState())


class PaidState(OrderState):
    name = "paid"

    def ship(self, order: "Order") -> None:
        print("Shipping order...")
        order._transition_to(ShippedState())

    def cancel(self, order: "Order") -> None:
        print("Issuing refund...")
        order._transition_to(CancelledState())


class ShippedState(OrderState):
    name = "shipped"


class CancelledState(OrderState):
    name = "cancelled"


class Order:
    def __init__(self) -> None:
        self._state: OrderState = PendingState()

    @property
    def state_name(self) -> str:
        return self._state.name

    def _transition_to(self, state: OrderState) -> None:
        self._state = state

    def pay(self) -> None:
        self._state.pay(self)

    def ship(self) -> None:
        self._state.ship(self)

    def cancel(self) -> None:
        self._state.cancel(self)


def run_demo() -> None:
    order = Order()
    order.pay()
    order.ship()
    try:
        order.cancel()
    except InvalidTransition as exc:
        print("Rejected:", exc)


if __name__ == "__main__":
    run_demo()
