"""Verify SMS channel selection in the coupled variant."""

import sys

sys.path.insert(0, ".")
from checkout_service import CheckoutService

svc = CheckoutService()
total = svc.checkout(
    {"name": "Ada", "phone": "+15550100", "coupon": "percent10"},
    [{"price": 100.0, "qty": 2}],
)
assert total == 180.0
assert len(svc.sms.sent) == 1, "customer without email must get SMS"
assert len(svc.smtp.sent) == 0, "no email without an address"
print(f"verify add-sms-channel coupled: total={total} sms=1 smtp=0 OK")
