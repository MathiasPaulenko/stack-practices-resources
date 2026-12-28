import type { Customer } from "./domain.ts";
import type { Notifier } from "./notify.ts";
import type { SmsGateway } from "./sms-gateway.ts";
import type { SmtpClient } from "./smtp-client.ts";

/** SMS adapter of the existing notifier port. */
export class SmsNotifier implements Notifier {
  private readonly sms: SmsGateway;

  constructor(sms: SmsGateway) {
    this.sms = sms;
  }

  sendConfirmation(customer: Customer, total: number): void {
    this.sms.send(customer.phone!, `Order confirmed: ${total}`);
  }
}

/**
 * New channel = new adapters of the existing port, plus a dispatcher
 * that picks the channel per customer. Checkout never learns about SMS.
 */
export class ChannelNotifier implements Notifier {
  private readonly smtp: SmtpClient;
  private readonly sms: SmsGateway;

  constructor(smtp: SmtpClient, sms: SmsGateway) {
    this.smtp = smtp;
    this.sms = sms;
  }

  sendConfirmation(customer: Customer, total: number): void {
    if (customer.email) {
      this.smtp.send(customer.email, `Order confirmed: ${total}`);
    } else {
      this.sms.send(customer.phone!, `Order confirmed: ${total}`);
    }
  }
}
