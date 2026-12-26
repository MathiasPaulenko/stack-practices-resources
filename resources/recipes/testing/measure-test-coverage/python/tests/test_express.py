import pytest

from coverage_gate_demo.shipping import shipping_cost


def test_express_small_order_pays_express_rate():
    assert shipping_cost(20, express=True) == 12.0


def test_negative_total_is_rejected():
    with pytest.raises(ValueError, match="positive"):
        shipping_cost(-1)
