/**
 * Order aggregate: the consistency boundary of the sales context.
 * Same invariants as the Python and Java versions.
 *
 * Zero dependencies: the tests run with the built-in node:test runner.
 */

export class DomainException extends Error {}
export class InvalidOperation extends DomainException {}
export class CurrencyMismatch extends DomainException {}

export const OrderStatus = Object.freeze({
  PENDING: 'pending',
  CONFIRMED: 'confirmed',
  CANCELLED: 'cancelled',
});

/**
 * Value object: immutable, no identity, compared by value.
 * Amount is integer minor units (cents) — floating point money
 * is a bug farm, and the invariant tests should not have to
 * tolerate rounding noise.
 */
export class Money {
  constructor(minorUnits, currency) {
    this.minorUnits = minorUnits;
    this.currency = currency;
    Object.freeze(this);
  }

  static usd(amount) {
    return new Money(Math.round(amount * 100), 'USD');
  }

  add(other) {
    if (this.currency !== other.currency) {
      throw new CurrencyMismatch(`Cannot add ${other.currency} to ${this.currency}`);
    }
    return new Money(this.minorUnits + other.minorUnits, this.currency);
  }

  multiply(factor) {
    return new Money(this.minorUnits * factor, this.currency);
  }

  equals(other) {
    return this.minorUnits === other.minorUnits && this.currency === other.currency;
  }
}

export class OrderLine {
  constructor(productId, quantity, unitPrice) {
    this.productId = productId;
    this.quantity = quantity;
    this.unitPrice = unitPrice;
    Object.freeze(this);
  }

  total() {
    return this.unitPrice.multiply(this.quantity);
  }
}

/** Domain event: something meaningful that already happened. */
export class OrderConfirmed {
  constructor(orderId, customerId, total) {
    this.orderId = orderId;
    this.customerId = customerId;
    this.total = total;
    this.confirmedAt = new Date();
  }
}

export const MAX_LINES_PER_ORDER = 50;

/** Aggregate root. All modifications go through these methods. */
export class Order {
  #lines = [];
  #status = OrderStatus.PENDING;
  #events = [];

  constructor(orderId, customerId) {
    this.orderId = orderId;
    this.customerId = customerId;
  }

  get status() {
    return this.#status;
  }

  get lines() {
    return [...this.#lines];
  }

  addLine(productId, quantity, unitPrice) {
    if (this.#status !== OrderStatus.PENDING) {
      throw new InvalidOperation('Cannot modify a confirmed order');
    }
    if (this.#lines.length >= MAX_LINES_PER_ORDER) {
      throw new DomainException(`Max ${MAX_LINES_PER_ORDER} lines per order`);
    }
    if (quantity <= 0) {
      throw new DomainException('Quantity must be positive');
    }
    if (this.#lines.length > 0 && unitPrice.currency !== this.#lines[0].unitPrice.currency) {
      throw new CurrencyMismatch('All lines of an order share one currency');
    }
    this.#lines.push(new OrderLine(productId, quantity, unitPrice));
  }

  total() {
    if (this.#lines.length === 0) {
      return new Money(0, 'USD');
    }
    return this.#lines
      .slice(1)
      .reduce((sum, line) => sum.add(line.total()), this.#lines[0].total());
  }

  confirm() {
    if (this.#lines.length === 0) {
      throw new DomainException('Cannot confirm an empty order');
    }
    if (this.total().minorUnits <= 0) {
      throw new DomainException('Total must be positive');
    }
    this.#status = OrderStatus.CONFIRMED;
    this.#events.push(new OrderConfirmed(this.orderId, this.customerId, this.total()));
  }

  cancel() {
    if (this.#status === OrderStatus.CONFIRMED) {
      throw new InvalidOperation('Cannot cancel a confirmed order');
    }
    this.#status = OrderStatus.CANCELLED;
  }

  /** Drain pending domain events exactly once. */
  pullEvents() {
    const drained = this.#events;
    this.#events = [];
    return drained;
  }
}
