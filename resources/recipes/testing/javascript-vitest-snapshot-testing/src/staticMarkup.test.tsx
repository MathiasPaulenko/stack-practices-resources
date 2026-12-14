// src/staticMarkup.test.tsx
import { renderToStaticMarkup } from 'react-dom/server';
import { expect, test } from 'vitest';

import { PriceTag } from './PriceTag';

test('stores static HTML with its original file extension', async () => {
  const html = renderToStaticMarkup(
    <PriceTag name="Weekend pass" price={42.5} sale />,
  );

  await expect(html).toMatchFileSnapshot('./snapshots/price-tag.html');
});
