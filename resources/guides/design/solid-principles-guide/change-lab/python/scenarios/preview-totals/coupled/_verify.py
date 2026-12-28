"""Verify preview in the coupled variant: correct total, no side effects.
The assertions can only inspect state because the lab versions of smtp/db
expose it — in production code these clients are private, and the same
test needs monkeypatching."""

import sys

sys.path.insert(0, ".")
from checkout_service import CheckoutService

svc = CheckoutService()
total = svc.preview(
    {"name": "Ada", "email": "ada@example.com", "coupon": "percent10"},
    [{"price": 100.0, "qty": 2}],
)
assert total == 180.0, f"preview total: {total}"
assert len(svc.db.rows) == 0, "preview must not persist"
assert len(svc.smtp.sent) == 0, "preview must not notify"
print(f"verify preview-totals coupled: total={total} rows=0 sent=0 OK")
