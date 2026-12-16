from dataclasses import dataclass


@dataclass(frozen=True)
class LineItem:
    unit_price_cents: int
    quantity: int


class OrderPricing:
    def total_cents(self, items, discount_code=None, tax_basis_points=0):
        for item in items:
            if item.unit_price_cents < 0 or item.quantity < 0:
                raise ValueError("line item amounts cannot be negative")

        subtotal = sum(item.unit_price_cents * item.quantity for item in items)
        discount = 0
        if discount_code is not None:
            discount = (subtotal * 10 + 50) // 100
        return subtotal - discount
