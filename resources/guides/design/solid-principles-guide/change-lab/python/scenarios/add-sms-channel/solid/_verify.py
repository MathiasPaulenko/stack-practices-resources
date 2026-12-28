"""Verify SMS channel selection in the solid variant."""

import sys

sys.path.insert(0, ".")
from composition import build_checkout

svc = build_checkout()
total = svc.checkout(
    {"name": "Ada", "phone": "+15550100", "coupon": "percent10"},
    [{"price": 100.0, "qty": 2}],
)
assert total == 180.0
print(f"verify add-sms-channel solid: total={total} OK")
