"""Coupled baseline: one service computes prices, notifies and persists.
Every change axis lands in this file."""

from order_database import OrderDatabase
from smtp_client import SmtpClient


class CheckoutService:
    def __init__(self):
        self.smtp = SmtpClient()
        self.db = OrderDatabase()

    def checkout(self, customer: dict, items: list[dict]) -> float:
        subtotal = sum(i["price"] * i["qty"] for i in items)
        coupon = customer.get("coupon")
        if coupon == "percent10":
            total = round(subtotal * 0.9, 2)
        elif coupon == "flat200" and subtotal >= 1000:
            total = round(subtotal - 200, 2)
        else:
            total = round(subtotal, 2)
        self.db.insert({"customer": customer["name"], "total": total})
        self.smtp.send(customer["email"], f"Order confirmed: {total}")
        return total
