/**
 * Same invariant tests as the Python and Java suites.
 * Zero dependencies: node --test order-aggregate.test.js
 */
import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
  CurrencyMismatch,
  DomainException,
  InvalidOperation,
  MAX_LINES_PER_ORDER,
  Money,
  Order,
  OrderConfirmed,
  OrderStatus,
} from './order-aggregate.js';

const usd = (amount) => Money.usd(amount);

function pendingOrder() {
  const order = new Order('order-1', 'customer-1');
  order.addLine('prod-1', 2, usd(10));
  return order;
}

// --- invariant: a confirmed order is closed for modification ---

test('cannot add line to confirmed order', () => {
  const order = pendingOrder();
  order.confirm();
  assert.throws(() => order.addLine('prod-2', 1, usd(5)), InvalidOperation);
});

test('cannot cancel confirmed order', () => {
  const order = pendingOrder();
  order.confirm();
  assert.throws(() => order.cancel(), InvalidOperation);
});

test('can cancel pending order', () => {
  const order = pendingOrder();
  order.cancel();
  assert.equal(order.status, OrderStatus.CANCELLED);
});

// --- invariant: an order needs lines to confirm ---

test('cannot confirm empty order', () => {
  const order = new Order('order-1', 'customer-1');
  assert.throws(() => order.confirm(), DomainException);
});

test('confirm empty order publishes no event', () => {
  const order = new Order('order-1', 'customer-1');
  assert.throws(() => order.confirm(), DomainException);
  assert.deepEqual(order.pullEvents(), []);
});

// --- invariant: line count is bounded ---

test('max lines per order enforced', () => {
  const order = new Order('order-1', 'customer-1');
  for (let i = 0; i < MAX_LINES_PER_ORDER; i++) {
    order.addLine(`prod-${i}`, 1, usd(1));
  }
  assert.throws(() => order.addLine('prod-overflow', 1, usd(1)), DomainException);
});

// --- invariant: quantity is positive ---

test('zero quantity rejected', () => {
  const order = new Order('order-1', 'customer-1');
  assert.throws(() => order.addLine('prod-1', 0, usd(10)), DomainException);
});

test('negative quantity rejected', () => {
  const order = new Order('order-1', 'customer-1');
  assert.throws(() => order.addLine('prod-1', -3, usd(10)), DomainException);
});

// --- invariant: one currency per order ---

test('mixed currency lines rejected', () => {
  const order = new Order('order-1', 'customer-1');
  order.addLine('prod-1', 1, usd(10));
  assert.throws(
    () => order.addLine('prod-2', 1, new Money(1000, 'EUR')),
    CurrencyMismatch,
  );
});

test('money add across currencies rejected', () => {
  assert.throws(() => usd(10).add(new Money(500, 'EUR')), CurrencyMismatch);
});

// --- value objects compare by value ---

test('money equality by value', () => {
  assert.ok(usd(10).equals(usd(10)));
  assert.ok(!usd(10).equals(usd(5)));
  assert.ok(!usd(10).equals(new Money(1000, 'EUR')));
});

test('money is immutable', () => {
  const price = usd(10);
  assert.throws(() => {
    price.minorUnits = 9900;
  }, TypeError);
});

// --- the aggregate publishes what happened, exactly once ---

test('confirm publishes order confirmed with total', () => {
  const order = pendingOrder();
  order.addLine('prod-2', 1, usd(30));
  order.confirm();
  const events = order.pullEvents();
  assert.equal(events.length, 1);
  assert.ok(events[0] instanceof OrderConfirmed);
  assert.ok(events[0].total.equals(usd(50)));
});

test('pull events drains exactly once', () => {
  const order = pendingOrder();
  order.confirm();
  const first = order.pullEvents();
  const second = order.pullEvents();
  assert.equal(first.length, 1);
  assert.deepEqual(second, []);
});

// --- the total is derived, never stored ---

test('total reflects lines and quantities', () => {
  const order = new Order('order-1', 'customer-1');
  order.addLine('prod-1', 2, usd(10));
  order.addLine('prod-2', 3, usd(5));
  assert.ok(order.total().equals(usd(35)));
});

test('empty order total is zero', () => {
  const order = new Order('order-1', 'customer-1');
  assert.equal(order.total().minorUnits, 0);
});
