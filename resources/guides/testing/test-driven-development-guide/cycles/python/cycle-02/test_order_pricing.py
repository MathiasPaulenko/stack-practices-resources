import pytest

from order_pricing import LineItem, OrderPricing


def test_empty_order_totals_zero():
    pricing = OrderPricing()

    assert pricing.total_cents([]) == 0


def test_sums_line_item_totals():
    pricing = OrderPricing()
    items = [LineItem(unit_price_cents=1000, quantity=2), LineItem(unit_price_cents=250, quantity=1)]

    assert pricing.total_cents(items) == 2250
