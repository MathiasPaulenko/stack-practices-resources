import pytest

from order_pricing import LineItem, OrderPricing


def test_empty_order_totals_zero():
    pricing = OrderPricing()

    assert pricing.total_cents([]) == 0


def test_sums_line_item_totals():
    pricing = OrderPricing()
    items = [LineItem(unit_price_cents=1000, quantity=2), LineItem(unit_price_cents=250, quantity=1)]

    assert pricing.total_cents(items) == 2250


@pytest.mark.parametrize(
    "item",
    [
        LineItem(unit_price_cents=-1, quantity=1),
        LineItem(unit_price_cents=100, quantity=-1),
    ],
)
def test_rejects_negative_amounts(item):
    pricing = OrderPricing()

    with pytest.raises(ValueError, match="cannot be negative"):
        pricing.total_cents([item])


def test_applies_save10_discount():
    pricing = OrderPricing()
    items = [LineItem(unit_price_cents=2000, quantity=1)]

    assert pricing.total_cents(items, discount_code="SAVE10") == 1800


def test_rounds_discount_half_up_to_cents():
    pricing = OrderPricing()
    items = [LineItem(unit_price_cents=999, quantity=1)]

    assert pricing.total_cents(items, discount_code="SAVE10") == 899


def test_ignores_unknown_discount_codes():
    pricing = OrderPricing()
    items = [LineItem(unit_price_cents=2000, quantity=1)]

    assert pricing.total_cents(items, discount_code="NOPE") == 2000


def test_caps_large_discounts():
    pricing = OrderPricing()
    items = [LineItem(unit_price_cents=20000, quantity=1)]

    assert pricing.total_cents(items, discount_code="SAVE20CAPPED") == 17500


def test_rounds_tax_half_up_to_cents():
    pricing = OrderPricing()
    items = [LineItem(unit_price_cents=100, quantity=1)]

    assert pricing.total_cents(items, tax_basis_points=50) == 101


def test_calculates_tax_after_discount():
    pricing = OrderPricing()
    items = [LineItem(unit_price_cents=2000, quantity=1)]

    assert pricing.total_cents(items, discount_code="SAVE10", tax_basis_points=1000) == 1980


def test_rejects_negative_tax_rates():
    pricing = OrderPricing()
    items = [LineItem(unit_price_cents=100, quantity=1)]

    with pytest.raises(ValueError, match="tax rate cannot be negative"):
        pricing.total_cents(items, tax_basis_points=-1)
