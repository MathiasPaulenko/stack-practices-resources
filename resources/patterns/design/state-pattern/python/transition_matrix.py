"""Print the result of every state/event pair in the order lifecycle."""

import io
from contextlib import redirect_stdout

from state_pattern import (
    CancelledState,
    InvalidTransition,
    Order,
    PaidState,
    PendingState,
    ShippedState,
)

STATES = [
    ("pending", PendingState),
    ("paid", PaidState),
    ("shipped", ShippedState),
    ("cancelled", CancelledState),
]
EVENTS = ("pay", "ship", "cancel")


def order_in(state_class):
    order = Order()
    order._transition_to(state_class())
    return order


def main() -> None:
    print("state,event,result,state_after,effect")
    for state_name, state_class in STATES:
        for event in EVENTS:
            order = order_in(state_class)
            output = io.StringIO()
            try:
                with redirect_stdout(output):
                    getattr(order, event)()
                result = order.state_name
            except InvalidTransition as exc:
                result = f"error:{exc}"
            state_after = order.state_name
            effect = output.getvalue().strip().replace("\n", " / ") or "-"
            print(f"{state_name},{event},{result},{state_after},{effect}")


if __name__ == "__main__":
    main()
