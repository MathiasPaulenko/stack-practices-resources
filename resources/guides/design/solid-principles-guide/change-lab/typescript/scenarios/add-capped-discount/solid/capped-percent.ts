import type { DiscountPolicy } from "./pricing.ts";
import { round2 } from "./domain.ts";

/**
 * The new discount rule is a new class in a new file.
 * Nothing that already worked gets edited.
 */
export class CappedPercentOff implements DiscountPolicy {
  private readonly percent: number;
  private readonly cap: number;

  constructor(percent: number, cap: number) {
    this.percent = percent;
    this.cap = cap;
  }

  apply(subtotal: number): number {
    const discount = Math.min((subtotal * this.percent) / 100, this.cap);
    return round2(subtotal - discount);
  }
}
