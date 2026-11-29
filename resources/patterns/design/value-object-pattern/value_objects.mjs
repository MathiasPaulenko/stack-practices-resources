// Value Object pattern examples: immutable objects defined by their attributes.
//
// Usage:
//   node value_objects.mjs

class EmailAddress {
  constructor(value) {
    if (!/^[^@]+@[^@]+\.[^@]+$/.test(value)) {
      throw new Error(`Invalid email: ${value}`);
    }
    this._value = value;
    Object.freeze(this);
  }

  get value() { return this._value; }
  domain() { return this._value.split('@')[1]; }
  localPart() { return this._value.split('@')[0]; }

  equals(other) {
    return other instanceof EmailAddress && this._value === other._value;
  }
}

class Money {
  // amount is integer cents, never float
  constructor(amount, currency) {
    if (amount < 0) throw new Error('Amount cannot be negative');
    if (!currency || currency.length !== 3) throw new Error('Invalid currency code');
    this._amount = amount;
    this._currency = currency;
    Object.freeze(this);
  }

  get amount() { return this._amount; }
  get currency() { return this._currency; }

  add(other) {
    if (this._currency !== other._currency) throw new Error('Currency mismatch');
    return new Money(this._amount + other._amount, this._currency);
  }

  equals(other) {
    return other instanceof Money
      && this._amount === other._amount
      && this._currency === other._currency;
  }

  toString() {
    return `${this._currency} ${(this._amount / 100).toFixed(2)}`;
  }
}

const email = new EmailAddress('alice@example.com');
console.log(email.domain(), email.localPart());

const price = new Money(1999, 'USD');
console.log(price.add(new Money(200, 'USD')).toString()); // USD 21.99

// Equality by value
console.log(price.equals(new Money(1999, 'USD'))); // true
console.log(price === new Money(1999, 'USD'));     // false — different instances

try {
  new Money(-5, 'USD');
} catch (e) {
  console.log('Rejected:', e.message);
}
