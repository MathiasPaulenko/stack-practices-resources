import assert from 'node:assert/strict';
import test from 'node:test';

import { shippingCost } from '../src/shipping.js';

test('express small order pays express rate', () => {
  assert.equal(shippingCost(20, true), 12);
});

test('negative total is rejected', () => {
  assert.throws(() => shippingCost(-1), /positive/);
});
