"""Checkout orchestrates ports. It contains no pricing, transport
or persistence decisions, so those changes never land here."""

from notify import Notifier
from pricing import DiscountPolicy, NoDiscount, price_order
from repository import OrderRepository


class CheckoutService:
    def __init__(
        self,
        policies: dict[str, DiscountPolicy],
        notifier: Notifier,
        repository: OrderRepository,
    ):
        self.policies = policies
        self.notifier = notifier
        self.repository = repository

    def checkout(self, customer: dict, items: list[dict]) -> float:
        policy = self.policies.get(customer.get("coupon") or "", NoDiscount())
        total = price_order(items, policy)
        self.repository.save({"customer": customer["name"], "total": total})
        self.notifier.send_confirmation(customer, total)
        return total
