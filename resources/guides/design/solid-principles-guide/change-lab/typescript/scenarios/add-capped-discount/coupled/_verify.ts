import { CheckoutService } from "./checkout-service.ts";

const svc = new CheckoutService();
const big = svc.checkout(
  { name: "Ada", email: "ada@example.com", coupon: "vip15" },
  [{ price: 1000, qty: 2 }],
);
const small = svc.checkout(
  { name: "Bo", email: "bo@example.com", coupon: "vip15" },
  [{ price: 100, qty: 2 }],
);
if (big !== 1750) throw new Error(`cap should apply: ${big}`);
if (small !== 170) throw new Error(`no cap below threshold: ${small}`);
console.log(`verify add-capped-discount coupled: big=${big} small=${small} OK`);
