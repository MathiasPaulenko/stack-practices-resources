"""Proves what monkey-patching a scaffolded class does and does not guarantee."""

import traceback

from customer_base import Customer

lines = []

before = hasattr(Customer, "is_valid_email")
lines.append(f"before patch import — Customer has is_valid_email: {before}")

customer = Customer(id=1, name="Alice", email="alice@example.com")
try:
    customer.describe()
    lines.append("before patch import — describe() call: worked (unexpected)")
except AttributeError as exc:
    lines.append(f"before patch import — describe() raises AttributeError: {exc}")

import customer_custom  # noqa: E402,F401  (the import IS the patch)

after = hasattr(Customer, "is_valid_email")
lines.append(f"after patch import — Customer has is_valid_email: {after}")
lines.append(f"after patch import — describe(): {customer.describe()}")
lines.append(f"one class object mutated at runtime, not two types merged: {Customer.__module__}.{Customer.__qualname__}")

print("\n".join(lines))
