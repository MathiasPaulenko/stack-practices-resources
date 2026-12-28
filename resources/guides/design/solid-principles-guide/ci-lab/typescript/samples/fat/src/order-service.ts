/**
 * Blatant SRP and OCP violations: one class validates, prices with an
 * if/else chain that grows per release, notifies, persists and reports.
 * No static dependency rule will ever fire here — there is nothing
 * cross-module about being a mess.
 */
export class OrderService {
  private readonly orders: string[] = [];

  checkout(email: string | undefined, coupon: string | undefined, subtotal: number): number {
    if (!email) {
      throw new Error("email required");
    }
    let total: number;
    if (coupon === "percent10") {
      total = subtotal * 0.9;
    } else if (coupon === "flat200") {
      total = subtotal - 200;
    } else if (coupon === "vip15") {
      total = subtotal * 0.85;
    } else {
      total = subtotal;
    }
    this.orders.push(`${email}|${total}`);
    console.log(`SMTP -> ${email}: Order confirmed`);
    console.log(`INSERT INTO orders ... ${total}`);
    return total;
  }
}
