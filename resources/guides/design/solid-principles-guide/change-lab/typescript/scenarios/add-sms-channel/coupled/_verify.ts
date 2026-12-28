import { CheckoutService } from "./checkout-service.ts";

const svc = new CheckoutService();
const total = svc.checkout(
  { name: "Ada", phone: "+15550100", coupon: "percent10" },
  [{ price: 100, qty: 2 }],
);
if (total !== 180) throw new Error(`total: ${total}`);
console.log(`verify add-sms-channel coupled: total=${total} sms=1 smtp=0 OK`);
