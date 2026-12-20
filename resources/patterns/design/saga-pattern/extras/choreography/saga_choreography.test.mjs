import test from 'node:test';
import assert from 'node:assert/strict';
import { runOrderSaga } from './saga_choreography.mjs';

test('happy path flows through order, inventory and payment events', async () => {
  const result = await runOrderSaga();

  assert.deepEqual(result.events, ['OrderCreated', 'InventoryReserved', 'PaymentProcessed']);
  assert.equal(result.order.status, 'confirmed');
  assert.equal(result.inventoryService.reservations.get('order-1001').length, 1);
  assert.equal(result.paymentService.charges.get('order-1001').amount, 12900);
});

test('payment failure releases inventory and cancels the order', async () => {
  const result = await runOrderSaga({ failPayment: true });

  assert.deepEqual(result.events, ['OrderCreated', 'InventoryReserved', 'PaymentFailed']);
  assert.deepEqual(result.compensations, ['releaseInventory', 'cancelOrder']);
  assert.equal(result.order.status, 'cancelled');
  assert.equal(result.inventoryService.reservations.has('order-1001'), false);
  assert.equal(result.paymentService.charges.has('order-1001'), false);
});
