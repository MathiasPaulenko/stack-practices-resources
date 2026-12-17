"""Hand-written patch module. Importing it mutates the scaffolded class in place."""

from customer_base import Customer


def is_valid_email(self) -> bool:
    return "@" in self.email if self.email else False


def get_display_name(self) -> str:
    return f"{self.name} <{self.email}>"


Customer.is_valid_email = is_valid_email
Customer.get_display_name = get_display_name
