import { CappedPercentOff } from "./capped-percent.ts";
import { buildCheckout } from "./composition.ts";

const policy = new CappedPercentOff(15, 250);
if (policy.apply(2000) !== 1750) throw new Error("cap");
if (policy.apply(200) !== 170) throw new Error("no cap");

const svc = buildCheckout();
const total = svc.checkout(
  { name: "Ada", email: "ada@example.com", coupon: "vip15" },
  [{ price: 1000, qty: 2 }],
);
if (total !== 1750) throw new Error(`cap should apply: ${total}`);
console.log(`verify add-capped-discount solid: isolated+wired total=${total} OK`);
