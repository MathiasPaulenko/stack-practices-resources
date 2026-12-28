"""The new discount rule is a new class in a new file.
Nothing that already worked gets edited."""

from pricing import DiscountPolicy


class CappedPercentOff(DiscountPolicy):
    def __init__(self, percent: float, cap: float):
        self.percent = percent
        self.cap = cap

    def apply(self, subtotal: float) -> float:
        discount = min(subtotal * self.percent / 100, self.cap)
        return round(subtotal - discount, 2)
