"""Composition root: the one place that knows which implementations exist."""

from checkout import CheckoutService
from notify import EmailNotifier
from order_database import OrderDatabase
from pricing import DiscountPolicy, FlatOffAbove, NoDiscount, PercentOff
from repository import SqlOrderRepository
from smtp_client import SmtpClient


def build_policies() -> dict[str, DiscountPolicy]:
    return {
        "percent10": PercentOff(10),
        "flat200": FlatOffAbove(1000, 200),
    }


def build_checkout() -> CheckoutService:
    return CheckoutService(
        build_policies(),
        EmailNotifier(SmtpClient()),
        SqlOrderRepository(OrderDatabase()),
    )
