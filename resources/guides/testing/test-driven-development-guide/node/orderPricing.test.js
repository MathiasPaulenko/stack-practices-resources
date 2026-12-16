import { describe, expect, it } from 'vitest';

import { OrderPricing } from './orderPricing.js';

describe('OrderPricing', () => {
  it('totals zero for an empty order', () => {
    expect(new OrderPricing().totalCents([])).toBe(0);
  });

  it('sums line item totals', () => {
    const items = [
      { unitPriceCents: 1000, quantity: 2 },
      { unitPriceCents: 250, quantity: 1 },
    ];

    expect(new OrderPricing().totalCents(items)).toBe(2250);
  });

  it.each([
    { unitPriceCents: -1, quantity: 1 },
    { unitPriceCents: 100, quantity: -1 },
  ])('rejects negative amounts %#', (item) => {
    expect(() => new OrderPricing().totalCents([item])).toThrow('cannot be negative');
  });

  it('applies the SAVE10 discount', () => {
    const items = [{ unitPriceCents: 2000, quantity: 1 }];

    expect(new OrderPricing().totalCents(items, { discountCode: 'SAVE10' })).toBe(1800);
  });

  it('rounds discounts half up to cents', () => {
    const items = [{ unitPriceCents: 999, quantity: 1 }];

    expect(new OrderPricing().totalCents(items, { discountCode: 'SAVE10' })).toBe(899);
  });

  it('ignores unknown discount codes', () => {
    const items = [{ unitPriceCents: 2000, quantity: 1 }];

    expect(new OrderPricing().totalCents(items, { discountCode: 'NOPE' })).toBe(2000);
  });

  it('caps large discounts', () => {
    const items = [{ unitPriceCents: 20000, quantity: 1 }];

    expect(new OrderPricing().totalCents(items, { discountCode: 'SAVE20CAPPED' })).toBe(17500);
  });

  it('rounds tax half up to cents', () => {
    const items = [{ unitPriceCents: 100, quantity: 1 }];

    expect(new OrderPricing().totalCents(items, { taxBasisPoints: 50 })).toBe(101);
  });

  it('calculates tax after discount', () => {
    const items = [{ unitPriceCents: 2000, quantity: 1 }];

    expect(new OrderPricing().totalCents(items, { discountCode: 'SAVE10', taxBasisPoints: 1000 })).toBe(1980);
  });

  it('rejects negative tax rates', () => {
    const items = [{ unitPriceCents: 100, quantity: 1 }];

    expect(() => new OrderPricing().totalCents(items, { taxBasisPoints: -1 })).toThrow('tax rate cannot be negative');
  });
});
