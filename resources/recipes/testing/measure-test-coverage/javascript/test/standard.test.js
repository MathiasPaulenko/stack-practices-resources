import assert from 'node:assert/strict';
import test from 'node:test';

import { shippingCost } from '../src/shipping.js';

test('standard small order pays flat rate', () => {
  assert.equal(shippingCost(20), 5);
});

test('standard large order is free', () => {
  assert.equal(shippingCost(80), 0);
});
