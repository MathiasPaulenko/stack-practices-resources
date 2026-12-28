"""Coupled baseline + preview: a dry_run flag threaded through the method
that still owns pricing, persistence and notification."""

from order_database import OrderDatabase
from smtp_client import SmtpClient


class CheckoutService:
    def __init__(self):
        self.smtp = SmtpClient()
        self.db = OrderDatabase()

    def checkout(self, customer: dict, items: list[dict], dry_run: bool = False) -> float:
        subtotal = sum(i["price"] * i["qty"] for i in items)
        coupon = customer.get("coupon")
        if coupon == "percent10":
            total = round(subtotal * 0.9, 2)
        elif coupon == "flat200" and subtotal >= 1000:
            total = round(subtotal - 200, 2)
        else:
            total = round(subtotal, 2)
        if not dry_run:
            self.db.insert({"customer": customer["name"], "total": total})
            self.smtp.send(customer["email"], f"Order confirmed: {total}")
        return total

    def preview(self, customer: dict, items: list[dict]) -> float:
        return self.checkout(customer, items, dry_run=True)
