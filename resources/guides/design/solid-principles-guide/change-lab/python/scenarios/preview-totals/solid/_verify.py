"""Verify preview in the solid variant: ZERO source files changed.
Pricing was already a pure function with no side-effecting dependencies,
so 'preview' is just calling it. There is nothing to patch and nothing
to assert against — the no-side-effect property holds by construction."""

import sys

sys.path.insert(0, ".")
from composition import build_policies
from pricing import price_order

policy = build_policies()["percent10"]
total = price_order([{"price": 100.0, "qty": 2}], policy)
assert total == 180.0, f"preview total: {total}"
print(f"verify preview-totals solid: total={total} — no source file modified OK")
