import { CheckoutService } from "./checkout.ts";
import { OrderDatabase } from "./order-database.ts";
import type { DiscountPolicy } from "./pricing.ts";
import { FlatOffAbove, PercentOff } from "./pricing.ts";
import { SqlOrderRepository } from "./repository.ts";
import { SmsGateway } from "./sms-gateway.ts";
import { ChannelNotifier } from "./sms-notifier.ts";
import { SmtpClient } from "./smtp-client.ts";

/** Composition root: the one place that knows which implementations exist. */
export function buildPolicies(): Record<string, DiscountPolicy> {
  return {
    percent10: new PercentOff(10),
    flat200: new FlatOffAbove(1000, 200),
  };
}

export function buildCheckout(): CheckoutService {
  return new CheckoutService(
    buildPolicies(),
    new ChannelNotifier(new SmtpClient(), new SmsGateway()),
    new SqlOrderRepository(new OrderDatabase()),
  );
}
