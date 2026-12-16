const DISCOUNTS = {
  SAVE10: { percent: 10 },
  SAVE20CAPPED: { percent: 20, capCents: 2500 },
};

export class OrderPricing {
  totalCents(items, { discountCode = null, taxBasisPoints = 0 } = {}) {
    if (taxBasisPoints < 0) {
      throw new Error('tax rate cannot be negative');
    }

    for (const item of items) {
      if (item.unitPriceCents < 0 || item.quantity < 0) {
        throw new Error('line item amounts cannot be negative');
      }
    }

    const subtotal = items.reduce((sum, item) => sum + item.unitPriceCents * item.quantity, 0);
    const discount = this.discountCents(subtotal, discountCode);
    const taxable = Math.max(0, subtotal - discount);
    const tax = Math.floor((taxable * taxBasisPoints + 5000) / 10000);
    return taxable + tax;
  }

  discountCents(subtotal, discountCode) {
    const discount = DISCOUNTS[discountCode];
    if (!discount) {
      return 0;
    }

    const amount = Math.floor((subtotal * discount.percent + 50) / 100);
    if (discount.capCents !== undefined) {
      return Math.min(amount, discount.capCents);
    }
    return amount;
  }
}
