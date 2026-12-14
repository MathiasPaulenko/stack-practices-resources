// src/OrderStatus.test.tsx
import { render, screen } from '@testing-library/react';
import { expect, test, vi } from 'vitest';

import { OrderStatus } from './OrderStatus';

test('snapshots async output only after the injected data arrives', async () => {
  const loadStatus = vi.fn().mockResolvedValue({
    state: 'shipped',
    eta: '2026-12-18',
  });
  const { asFragment } = render(<OrderStatus loadStatus={loadStatus} />);

  expect(await screen.findByText('shipped')).toBeInTheDocument();
  expect(loadStatus).toHaveBeenCalledTimes(1);
  expect(asFragment()).toMatchSnapshot();
});
