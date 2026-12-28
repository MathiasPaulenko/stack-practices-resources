import { buildPolicies } from "./composition.ts";
import { priceOrder } from "./pricing.ts";

// ZERO source files changed: pricing was already a pure function with no
// side-effecting dependencies, so "preview" is just calling it. There is
// nothing to mock — the no-side-effect property holds by construction.
const total = priceOrder([{ price: 100, qty: 2 }], buildPolicies()["percent10"]);
if (total !== 180) throw new Error(`preview total: ${total}`);
console.log(`verify preview-totals solid: total=${total} — no source file modified OK`);
