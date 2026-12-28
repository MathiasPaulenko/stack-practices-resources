"""Coupled baseline + capped-percent coupon: the new rule lands inside
the same method that persists and notifies."""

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
        elif coupon == "vip15" and subtotal * 0.15 > 250:
            total = round(subtotal - 250, 2)
        elif coupon == "vip15":
            total = round(subtotal * 0.85, 2)
        else:
            total = round(subtotal, 2)
        self.db.insert({"customer": customer["name"], "total": total})
        self.smtp.send(customer["email"], f"Order confirmed: {total}")
        return total
