"""Order aggregate: the consistency boundary of the sales context.

Every invariant of an order is enforced by the aggregate root and
nowhere else. Application services can orchestrate, but they cannot
put an Order into an invalid state because there is no public path
around these guards.

Run the tests: pytest test_order_aggregate.py -v
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import List


class DomainException(Exception):
    """A business rule was violated."""


class InvalidOperation(DomainException):
    """The operation is not valid for the aggregate's current state."""


class CurrencyMismatch(DomainException):
    """Mixed currencies inside one order or one Money operation."""


class OrderStatus(Enum):
    PENDING = "pending"
    CONFIRMED = "confirmed"
    CANCELLED = "cancelled"


@dataclass(frozen=True)
class Money:
    """Value object: no identity, immutable, compared by value."""

    amount: Decimal
    currency: str

    def add(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise CurrencyMismatch(
                f"Cannot add {other.currency} to {self.currency}"
            )
        return Money(self.amount + other.amount, self.currency)

    def multiply(self, factor: int) -> "Money":
        return Money(self.amount * factor, self.currency)


@dataclass(frozen=True)
class OrderLine:
    product_id: str
    quantity: int
    unit_price: Money

    def total(self) -> Money:
        return self.unit_price.multiply(self.quantity)


@dataclass
class OrderConfirmed:
    """Domain event: something meaningful that already happened."""

    order_id: str
    customer_id: str
    total: Money
    confirmed_at: datetime = field(
        default_factory=lambda: datetime.now(timezone.utc)
    )


MAX_LINES_PER_ORDER = 50


class Order:
    """Aggregate root. All modifications to the order and its lines
    go through these methods, so every invariant lives in one place."""

    def __init__(self, order_id: str, customer_id: str):
        self.order_id = order_id
        self.customer_id = customer_id
        self._lines: List[OrderLine] = []
        self._status = OrderStatus.PENDING
        self._events: List = []

    @property
    def status(self) -> OrderStatus:
        return self._status

    @property
    def lines(self) -> List[OrderLine]:
        return list(self._lines)

    def add_line(self, product_id: str, quantity: int, unit_price: Money):
        if self._status != OrderStatus.PENDING:
            raise InvalidOperation("Cannot modify a confirmed order")
        if len(self._lines) >= MAX_LINES_PER_ORDER:
            raise DomainException(
                f"Max {MAX_LINES_PER_ORDER} lines per order"
            )
        if quantity <= 0:
            raise DomainException("Quantity must be positive")
        if self._lines and unit_price.currency != self._lines[0].unit_price.currency:
            raise CurrencyMismatch(
                "All lines of an order share one currency"
            )
        self._lines.append(OrderLine(product_id, quantity, unit_price))

    def total(self) -> Money:
        if not self._lines:
            return Money(Decimal("0"), "USD")
        result = self._lines[0].total()
        for line in self._lines[1:]:
            result = result.add(line.total())
        return result

    def confirm(self):
        if not self._lines:
            raise DomainException("Cannot confirm an empty order")
        if self.total().amount <= 0:
            raise DomainException("Total must be positive")
        self._status = OrderStatus.CONFIRMED
        self._events.append(
            OrderConfirmed(
                order_id=self.order_id,
                customer_id=self.customer_id,
                total=self.total(),
            )
        )

    def cancel(self):
        if self._status == OrderStatus.CONFIRMED:
            raise InvalidOperation("Cannot cancel a confirmed order")
        self._status = OrderStatus.CANCELLED

    def pull_events(self) -> List:
        """Drain pending domain events exactly once."""
        events = self._events
        self._events = []
        return events
