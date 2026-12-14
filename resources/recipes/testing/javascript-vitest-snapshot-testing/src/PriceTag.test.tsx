// src/PriceTag.test.tsx
import { render, screen } from '@testing-library/react';
import { expect, test } from 'vitest';

import { PriceTag } from './PriceTag';

test('records the sale state without losing the behavioral assertion', () => {
  const { asFragment } = render(
    <PriceTag name="Weekend pass" price={42.5} sale />,
  );

  expect(
    screen.getByRole('button', { name: /weekend pass/i }),
  ).toBeEnabled();
  expect(asFragment()).toMatchSnapshot();
});
