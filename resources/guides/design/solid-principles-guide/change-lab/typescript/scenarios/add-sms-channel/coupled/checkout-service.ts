import type { Customer, Item } from "./domain.ts";
import { round2 } from "./domain.ts";
import { OrderDatabase } from "./order-database.ts";
import { SmsGateway } from "./sms-gateway.ts";
import { SmtpClient } from "./smtp-client.ts";

/**
 * Coupled baseline + SMS: channel selection and a second transport
 * both land inside the service that already owned everything else.
 */
export class CheckoutService {
  private readonly smtp = new SmtpClient();
  private readonly sms = new SmsGateway();
  private readonly db = new OrderDatabase();

  checkout(customer: Customer, items: Item[]): number {
    const subtotal = items.reduce((sum, i) => sum + i.price * i.qty, 0);
    const coupon = customer.coupon;
    let total: number;
    if (coupon === "percent10") {
      total = round2(subtotal * 0.9);
    } else if (coupon === "flat200" && subtotal >= 1000) {
      total = round2(subtotal - 200);
    } else {
      total = round2(subtotal);
    }
    this.db.insert(`${customer.name}|${total}`);
    if (customer.email) {
      this.smtp.send(customer.email, `Order confirmed: ${total}`);
    } else {
      this.sms.send(customer.phone!, `Order confirmed: ${total}`);
    }
    return total;
  }
}
