"""Composition root: the one place that knows which implementations exist."""

from checkout import CheckoutService
from order_database import OrderDatabase
from pricing import DiscountPolicy, FlatOffAbove, NoDiscount, PercentOff
from repository import SqlOrderRepository
from sms_gateway import SmsGateway
from sms_notifier import ChannelNotifier
from smtp_client import SmtpClient


def build_policies() -> dict[str, DiscountPolicy]:
    return {
        "percent10": PercentOff(10),
        "flat200": FlatOffAbove(1000, 200),
    }


def build_checkout() -> CheckoutService:
    return CheckoutService(
        build_policies(),
        ChannelNotifier(SmtpClient(), SmsGateway()),
        SqlOrderRepository(OrderDatabase()),
    )
