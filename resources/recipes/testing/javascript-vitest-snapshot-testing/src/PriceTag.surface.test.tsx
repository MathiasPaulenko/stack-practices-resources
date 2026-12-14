import { render } from '@testing-library/react';
import { expect, test } from 'vitest';

import { PriceTag } from './PriceTag';

function renderPriceTag() {
  return render(<PriceTag name="Weekend pass" price={42.5} sale />);
}

test('surface comparison: document.body', () => {
  renderPriceTag();
  expect(document.body).toMatchSnapshot();
});

test('surface comparison: container.firstChild', () => {
  const { container } = renderPriceTag();
  expect(container.firstChild).toMatchSnapshot();
});

test('surface comparison: asFragment', () => {
  const { asFragment } = renderPriceTag();
  expect(asFragment()).toMatchSnapshot();
});
