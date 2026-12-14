// src/receipt.test.ts
import { expect, test } from 'vitest';

import { buildReceipt } from './receipt';

test('keeps unstable receipt fields out of the approved output', () => {
  const receipt = buildReceipt({ subtotal: 42.5, taxRate: 0.21 });

  expect(receipt).toMatchSnapshot({
    id: expect.any(String),
    createdAt: expect.any(String),
  });
});
