"""Verify the vip15 capped-percent coupon in the solid variant.
The new policy is also tested in isolation, with no service at all."""

import sys

sys.path.insert(0, ".")
from capped_percent import CappedPercentOff
from composition import build_checkout

policy = CappedPercentOff(15, 250)
assert policy.apply(2000.0) == 1750.0
assert policy.apply(200.0) == 170.0

svc = build_checkout()
total = svc.checkout(
    {"name": "Ada", "email": "ada@example.com", "coupon": "vip15"},
    [{"price": 1000.0, "qty": 2}],
)
assert total == 1750.0, f"cap should apply: {total}"
print(f"verify add-capped-discount solid: isolated+wired total={total} OK")
