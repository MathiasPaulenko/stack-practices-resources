from dataclasses import dataclass


@dataclass(frozen=True)
class LineItem:
    unit_price_cents: int
    quantity: int


class OrderPricing:
    def total_cents(self, items, discount_code=None, tax_basis_points=0):
        return sum(item.unit_price_cents * item.quantity for item in items)
