"""Coupled baseline + SMS: channel selection and a second transport
both land inside the service that already owned everything else."""

from order_database import OrderDatabase
from sms_gateway import SmsGateway
from smtp_client import SmtpClient


class CheckoutService:
    def __init__(self):
        self.smtp = SmtpClient()
        self.sms = SmsGateway()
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
        if customer.get("email"):
            self.smtp.send(customer["email"], f"Order confirmed: {total}")
        else:
            self.sms.send(customer["phone"], f"Order confirmed: {total}")
        return total
