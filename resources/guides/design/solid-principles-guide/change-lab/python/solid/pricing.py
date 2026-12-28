"""Pricing is a pure function of items plus a discount policy.
New discount rules are new classes, never edits to this file."""

from abc import ABC, abstractmethod


class DiscountPolicy(ABC):
    @abstractmethod
    def apply(self, subtotal: float) -> float:
        ...


class NoDiscount(DiscountPolicy):
    def apply(self, subtotal: float) -> float:
        return round(subtotal, 2)


class PercentOff(DiscountPolicy):
    def __init__(self, percent: float):
        self.percent = percent

    def apply(self, subtotal: float) -> float:
        return round(subtotal * (1 - self.percent / 100), 2)


class FlatOffAbove(DiscountPolicy):
    def __init__(self, threshold: float, amount: float):
        self.threshold = threshold
        self.amount = amount

    def apply(self, subtotal: float) -> float:
        if subtotal >= self.threshold:
            return round(subtotal - self.amount, 2)
        return round(subtotal, 2)


def subtotal_of(items: list[dict]) -> float:
    return sum(i["price"] * i["qty"] for i in items)


def price_order(items: list[dict], policy: DiscountPolicy) -> float:
    return policy.apply(subtotal_of(items))
