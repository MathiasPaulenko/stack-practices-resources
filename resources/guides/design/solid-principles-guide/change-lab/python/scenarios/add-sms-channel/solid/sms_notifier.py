"""New channel = new adapter of the existing port, plus a dispatcher
that picks the channel per customer. Checkout never learns about SMS."""

from notify import Notifier
from sms_gateway import SmsGateway
from smtp_client import SmtpClient


class SmsNotifier(Notifier):
    def __init__(self, sms: SmsGateway):
        self.sms = sms

    def send_confirmation(self, customer: dict, total: float) -> None:
        self.sms.send(customer["phone"], f"Order confirmed: {total}")


class ChannelNotifier(Notifier):
    def __init__(self, smtp: SmtpClient, sms: SmsGateway):
        self.smtp = smtp
        self.sms = sms

    def send_confirmation(self, customer: dict, total: float) -> None:
        if customer.get("email"):
            self.smtp.send(customer["email"], f"Order confirmed: {total}")
        else:
            self.sms.send(customer["phone"], f"Order confirmed: {total}")
