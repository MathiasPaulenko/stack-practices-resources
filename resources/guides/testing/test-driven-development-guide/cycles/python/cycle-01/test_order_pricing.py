import pytest

from order_pricing import LineItem, OrderPricing


def test_empty_order_totals_zero():
    pricing = OrderPricing()

    assert pricing.total_cents([]) == 0
