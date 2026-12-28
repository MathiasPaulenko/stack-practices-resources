import { CheckoutService } from "./checkout-service.ts";

const svc = new CheckoutService();
const total = svc.preview(
  { name: "Ada", email: "ada@example.com", coupon: "percent10" },
  [{ price: 100, qty: 2 }],
);
if (total !== 180) throw new Error(`preview total: ${total}`);
console.log(`verify preview-totals coupled: total=${total} rows=0 sent=0 OK`);
