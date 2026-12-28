import type { Customer } from "./domain.ts";
import type { SmtpClient } from "./smtp-client.ts";

/** The notifier port: what checkout needs, not how any channel works. */
export interface Notifier {
  sendConfirmation(customer: Customer, total: number): void;
}

export class EmailNotifier implements Notifier {
  private readonly smtp: SmtpClient;

  constructor(smtp: SmtpClient) {
    this.smtp = smtp;
  }

  sendConfirmation(customer: Customer, total: number): void {
    this.smtp.send(customer.email!, `Order confirmed: ${total}`);
  }
}
