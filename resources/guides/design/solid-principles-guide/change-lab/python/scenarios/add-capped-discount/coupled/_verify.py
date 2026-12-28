"""Verify the vip15 capped-percent coupon in the coupled variant."""

import sys

sys.path.insert(0, ".")
from checkout_service import CheckoutService

svc = CheckoutService()
big = svc.checkout(
    {"name": "Ada", "email": "ada@example.com", "coupon": "vip15"},
    [{"price": 1000.0, "qty": 2}],
)
small = svc.checkout(
    {"name": "Bo", "email": "bo@example.com", "coupon": "vip15"},
    [{"price": 100.0, "qty": 2}],
)
assert big == 1750.0, f"cap should apply: {big}"
assert small == 170.0, f"no cap below threshold: {small}"
print(f"verify add-capped-discount coupled: big={big} small={small} OK")
