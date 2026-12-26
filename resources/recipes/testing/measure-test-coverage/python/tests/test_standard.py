from coverage_gate_demo.shipping import shipping_cost


def test_standard_small_order_pays_flat_rate():
    assert shipping_cost(20) == 5.0


def test_standard_large_order_is_free():
    assert shipping_cost(80) == 0.0
