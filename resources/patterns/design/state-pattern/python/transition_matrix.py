"""Print the result of every state/event pair in the order lifecycle."""

import io
import sys
from contextlib import redirect_stdout

from state_pattern import (
    CancelledState,
    InvalidTransition,
    Order,
    PaidState,
    PendingState,
    ShippedState,
)
from table_driven import InvalidTransition as TableInvalidTransition
from table_driven import TableOrder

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


def table_order_in(state_name):
    return TableOrder(state_name)


def main() -> None:
    implementation = sys.argv[1] if len(sys.argv) > 1 else "class"
    if implementation not in {"class", "table"}:
        raise SystemExit("usage: python transition_matrix.py [class|table]")

    print("state,event,result,state_after,effect")
    for state_name, state_class in STATES:
        for event in EVENTS:
            if implementation == "table":
                order = table_order_in(state_name)
                invalid_transition = TableInvalidTransition
            else:
                order = order_in(state_class)
                invalid_transition = InvalidTransition
            output = io.StringIO()
            try:
                with redirect_stdout(output):
                    getattr(order, event)()
                result = order.state_name
            except invalid_transition as exc:
                result = f"error:{exc}"
            state_after = order.state_name
            effect = output.getvalue().strip().replace("\n", " / ") or "-"
            print(f"{state_name},{event},{result},{state_after},{effect}")


if __name__ == "__main__":
    main()
