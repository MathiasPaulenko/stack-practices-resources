"""Value Object pattern examples: immutable objects defined by their attributes.

Usage:
    python value_objects.py
"""

from dataclasses import dataclass
import re


@dataclass(frozen=True)
class EmailAddress:
    value: str

    def __post_init__(self):
        if not re.match(r"^[^@]+@[^@]+\.[^@]+$", self.value):
            raise ValueError(f"Invalid email: {self.value}")

    def domain(self) -> str:
        return self.value.split("@")[1]

    def local_part(self) -> str:
        return self.value.split("@")[0]


@dataclass(frozen=True)
class Money:
    # amount is integer cents, never float
    amount: int
    currency: str

    def __post_init__(self):
        if self.amount < 0:
            raise ValueError("Amount cannot be negative")
        if len(self.currency) != 3:
            raise ValueError("Currency must be a 3-letter code")

    def add(self, other: "Money") -> "Money":
        if self.currency != other.currency:
            raise ValueError("Currency mismatch")
        return Money(self.amount + other.amount, self.currency)

    def __str__(self):
        return f"{self.currency} {self.amount / 100:.2f}"


if __name__ == "__main__":
    email = EmailAddress("alice@example.com")
    print(email.domain(), email.local_part())

    price = Money(1999, "USD")
    total = price.add(Money(200, "USD"))
    print(total)  # USD 21.99

    # Equality by value: two instances with the same attributes are equal
    print(Money(1999, "USD") == Money(1999, "USD"))  # True
    print(price == Money(1999, "USD"))               # True

    try:
        Money(-5, "USD")
    except ValueError as e:
        print("Rejected:", e)
