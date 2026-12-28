import type { Customer, Item } from "./domain.ts";
import { round2 } from "./domain.ts";
import { OrderDatabase } from "./order-database.ts";
import { SmtpClient } from "./smtp-client.ts";

/**
 * Coupled baseline + capped-percent coupon: the new rule lands inside
 * the same method that persists and notifies.
 */
export class CheckoutService {
  private readonly smtp = new SmtpClient();
  private readonly db = new OrderDatabase();

  checkout(customer: Customer, items: Item[]): number {
    const subtotal = items.reduce((sum, i) => sum + i.price * i.qty, 0);
    const coupon = customer.coupon;
    let total: number;
    if (coupon === "percent10") {
      total = round2(subtotal * 0.9);
    } else if (coupon === "flat200" && subtotal >= 1000) {
      total = round2(subtotal - 200);
    } else if (coupon === "vip15" && subtotal * 0.15 > 250) {
      total = round2(subtotal - 250);
    } else if (coupon === "vip15") {
      total = round2(subtotal * 0.85);
    } else {
      total = round2(subtotal);
    }
    this.db.insert(`${customer.name}|${total}`);
    this.smtp.send(customer.email!, `Order confirmed: ${total}`);
    return total;
  }
}
