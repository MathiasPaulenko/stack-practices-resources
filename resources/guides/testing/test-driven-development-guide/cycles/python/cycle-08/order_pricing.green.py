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
        percent = 0
        cap_cents = None
        if discount_code == "SAVE10":
            percent = 10
        elif discount_code == "SAVE20CAPPED":
            percent = 20
            cap_cents = 2500

        discount = (subtotal * percent + 50) // 100
        if cap_cents is not None:
            discount = min(discount, cap_cents)

        tax = (subtotal * tax_basis_points + 5000) // 10000
        return subtotal - discount + tax
