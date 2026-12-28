import { sendEmail } from "../infra/smtp.ts";

/** DIP violation: the domain reaches down into infrastructure. */
export function checkout(customerEmail: string, total: number): void {
  sendEmail(customerEmail, `Order confirmed: ${total}`);
}
