import { buildCheckout } from "./composition.ts";

const svc = buildCheckout();
const total = svc.checkout(
  { name: "Ada", phone: "+15550100", coupon: "percent10" },
  [{ price: 100, qty: 2 }],
);
if (total !== 180) throw new Error(`total: ${total}`);
console.log(`verify add-sms-channel solid: total=${total} OK`);
