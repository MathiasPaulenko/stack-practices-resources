"""Scaffolded dataclass, regenerated on schema changes. Do not edit by hand."""

from dataclasses import dataclass


@dataclass
class Customer:
    id: int
    name: str
    email: str

    def describe(self) -> str:
        validity = "valid" if self.is_valid_email() else "invalid"
        return f"{self.get_display_name()} ({validity})"
