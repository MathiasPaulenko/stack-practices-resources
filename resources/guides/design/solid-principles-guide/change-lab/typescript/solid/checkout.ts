import type { Customer, Item } from "./domain.ts";
import type { Notifier } from "./notify.ts";
import type { DiscountPolicy } from "./pricing.ts";
import { NoDiscount, priceOrder } from "./pricing.ts";
import type { OrderRepository } from "./repository.ts";

/**
 * Checkout orchestrates ports. It contains no pricing, transport
 * or persistence decisions, so those changes never land here.
 */
export class CheckoutService {
  private readonly policies: Record<string, DiscountPolicy>;
  private readonly notifier: Notifier;
  private readonly repository: OrderRepository;

  constructor(
    policies: Record<string, DiscountPolicy>,
    notifier: Notifier,
    repository: OrderRepository,
  ) {
    this.policies = policies;
    this.notifier = notifier;
    this.repository = repository;
  }

  checkout(customer: Customer, items: Item[]): number {
    const policy = this.policies[customer.coupon ?? ""] ?? new NoDiscount();
    const total = priceOrder(items, policy);
    this.repository.save(`${customer.name}|${total}`);
    this.notifier.sendConfirmation(customer, total);
    return total;
  }
}
