import type { Item } from "./domain.ts";
import { round2 } from "./domain.ts";

/** New discount rules are new classes, never edits to existing ones. */
export interface DiscountPolicy {
  apply(subtotal: number): number;
}

export class NoDiscount implements DiscountPolicy {
  apply(subtotal: number): number {
    return round2(subtotal);
  }
}

export class PercentOff implements DiscountPolicy {
  private readonly percent: number;

  constructor(percent: number) {
    this.percent = percent;
  }

  apply(subtotal: number): number {
    return round2(subtotal * (1 - this.percent / 100));
  }
}

export class FlatOffAbove implements DiscountPolicy {
  private readonly threshold: number;
  private readonly amount: number;

  constructor(threshold: number, amount: number) {
    this.threshold = threshold;
    this.amount = amount;
  }

  apply(subtotal: number): number {
    if (subtotal >= this.threshold) {
      return round2(subtotal - this.amount);
    }
    return round2(subtotal);
  }
}

/** Pricing is a pure function of items plus a discount policy. */
export function subtotalOf(items: Item[]): number {
  return items.reduce((sum, i) => sum + i.price * i.qty, 0);
}

export function priceOrder(items: Item[], policy: DiscountPolicy): number {
  return policy.apply(subtotalOf(items));
}
