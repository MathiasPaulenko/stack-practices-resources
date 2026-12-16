from dataclasses import dataclass


@dataclass(frozen=True)
class LineItem:
    unit_price_cents: int
    quantity: int


@dataclass(frozen=True)
class Discount:
    percent: int
    cap_cents: int | None = None


class OrderPricing:
    DISCOUNTS = {
        "SAVE10": Discount(percent=10),
        "SAVE20CAPPED": Discount(percent=20, cap_cents=2500),
    }

    def total_cents(self, items, discount_code=None, tax_basis_points=0):
        if tax_basis_points < 0:
            raise ValueError("tax rate cannot be negative")

        for item in items:
            if item.unit_price_cents < 0 or item.quantity < 0:
                raise ValueError("line item amounts cannot be negative")

        subtotal = sum(item.unit_price_cents * item.quantity for item in items)
        discount = self._discount_cents(subtotal, discount_code)
        taxable = max(0, subtotal - discount)
        tax = self._tax_cents(taxable, tax_basis_points)
        return taxable + tax

    def _discount_cents(self, subtotal, discount_code):
        discount = self.DISCOUNTS.get(discount_code)
        if discount is None:
            return 0

        amount = (subtotal * discount.percent + 50) // 100
        if discount.cap_cents is not None:
            return min(amount, discount.cap_cents)
        return amount

    def _tax_cents(self, taxable, tax_basis_points):
        return (taxable * tax_basis_points + 5000) // 10000
