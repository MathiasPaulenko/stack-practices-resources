import { CappedPercentOff } from "./capped-percent.ts";
import { CheckoutService } from "./checkout.ts";
import { EmailNotifier } from "./notify.ts";
import { OrderDatabase } from "./order-database.ts";
import type { DiscountPolicy } from "./pricing.ts";
import { FlatOffAbove, PercentOff } from "./pricing.ts";
import { SqlOrderRepository } from "./repository.ts";
import { SmtpClient } from "./smtp-client.ts";

/** Composition root: the one place that knows which implementations exist. */
export function buildPolicies(): Record<string, DiscountPolicy> {
  return {
    percent10: new PercentOff(10),
    flat200: new FlatOffAbove(1000, 200),
    vip15: new CappedPercentOff(15, 250),
  };
}

export function buildCheckout(): CheckoutService {
  return new CheckoutService(
    buildPolicies(),
    new EmailNotifier(new SmtpClient()),
    new SqlOrderRepository(new OrderDatabase()),
  );
}
