import type { Customer, Item } from "./domain.ts";
import { round2 } from "./domain.ts";
import { OrderDatabase } from "./order-database.ts";
import { SmtpClient } from "./smtp-client.ts";

/**
 * Coupled baseline + preview: a dryRun flag threaded through the method
 * that still owns pricing, persistence and notification.
 */
export class CheckoutService {
  private readonly smtp = new SmtpClient();
  private readonly db = new OrderDatabase();

  checkout(customer: Customer, items: Item[], dryRun = false): number {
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
    if (!dryRun) {
      this.db.insert(`${customer.name}|${total}`);
      this.smtp.send(customer.email!, `Order confirmed: ${total}`);
    }
    return total;
  }

  preview(customer: Customer, items: Item[]): number {
    return this.checkout(customer, items, true);
  }
}
