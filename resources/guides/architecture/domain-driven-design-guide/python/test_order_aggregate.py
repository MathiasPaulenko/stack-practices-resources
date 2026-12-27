"""Invariant tests for the Order aggregate.

These tests exercise behavior through the aggregate root's public
methods. None of them reads private state: if a test needs reflection
to reach inside the aggregate, the aggregate's interface is wrong.

Run: pytest test_order_aggregate.py -v
"""
import pytest
from decimal import Decimal

from order_aggregate import (
    CurrencyMismatch,
    DomainException,
    InvalidOperation,
    MAX_LINES_PER_ORDER,
    Money,
    Order,
    OrderConfirmed,
    OrderStatus,
)


def usd(amount: str) -> Money:
    return Money(Decimal(amount), "USD")


def pending_order() -> Order:
    order = Order("order-1", "customer-1")
    order.add_line("prod-1", 2, usd("10"))
    return order


# --- invariant: a confirmed order is closed for modification ---

def test_cannot_add_line_to_confirmed_order():
    order = pending_order()
    order.confirm()
    with pytest.raises(InvalidOperation):
        order.add_line("prod-2", 1, usd("5"))


def test_cannot_cancel_confirmed_order():
    order = pending_order()
    order.confirm()
    with pytest.raises(InvalidOperation):
        order.cancel()


def test_can_cancel_pending_order():
    order = pending_order()
    order.cancel()
    assert order.status == OrderStatus.CANCELLED


# --- invariant: an order needs lines and a positive total to confirm ---

def test_cannot_confirm_empty_order():
    order = Order("order-1", "customer-1")
    with pytest.raises(DomainException):
        order.confirm()


def test_confirm_empty_order_publishes_no_event():
    order = Order("order-1", "customer-1")
    with pytest.raises(DomainException):
        order.confirm()
    assert order.pull_events() == []


# --- invariant: line count is bounded to keep the aggregate small ---

def test_max_lines_per_order_enforced():
    order = Order("order-1", "customer-1")
    for i in range(MAX_LINES_PER_ORDER):
        order.add_line(f"prod-{i}", 1, usd("1"))
    with pytest.raises(DomainException):
        order.add_line("prod-overflow", 1, usd("1"))


# --- invariant: quantity is positive ---

def test_zero_quantity_rejected():
    order = Order("order-1", "customer-1")
    with pytest.raises(DomainException):
        order.add_line("prod-1", 0, usd("10"))


def test_negative_quantity_rejected():
    order = Order("order-1", "customer-1")
    with pytest.raises(DomainException):
        order.add_line("prod-1", -3, usd("10"))


# --- invariant: one currency per order ---

def test_mixed_currency_lines_rejected():
    order = Order("order-1", "customer-1")
    order.add_line("prod-1", 1, usd("10"))
    with pytest.raises(CurrencyMismatch):
        order.add_line("prod-2", 1, Money(Decimal("10"), "EUR"))


def test_money_add_across_currencies_rejected():
    with pytest.raises(CurrencyMismatch):
        usd("10").add(Money(Decimal("5"), "EUR"))


# --- value objects compare by value, not identity ---

def test_money_equality_by_value():
    assert usd("10") == usd("10")
    assert usd("10") != usd("5")
    assert usd("10") != Money(Decimal("10"), "EUR")


def test_money_is_immutable():
    price = usd("10")
    with pytest.raises(AttributeError):
        price.amount = Decimal("99")  # type: ignore[misc]


# --- the aggregate publishes what happened, exactly once ---

def test_confirm_publishes_order_confirmed_with_total():
    order = pending_order()
    order.add_line("prod-2", 1, usd("30"))
    order.confirm()
    events = order.pull_events()
    assert len(events) == 1
    assert isinstance(events[0], OrderConfirmed)
    assert events[0].total == usd("50")


def test_pull_events_drains_exactly_once():
    order = pending_order()
    order.confirm()
    first = order.pull_events()
    second = order.pull_events()
    assert len(first) == 1
    assert second == []


# --- the total is derived, never stored ---

def test_total_reflects_lines_and_quantities():
    order = Order("order-1", "customer-1")
    order.add_line("prod-1", 2, usd("10"))
    order.add_line("prod-2", 3, usd("5"))
    assert order.total() == usd("35")


def test_empty_order_total_is_zero():
    order = Order("order-1", "customer-1")
    assert order.total().amount == Decimal("0")
