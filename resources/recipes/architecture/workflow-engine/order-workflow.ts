import { proxyActivities } from '@temporalio/workflow';
import type * as activities from './activities';

export interface Order {
  id: string;
  customerEmail: string;
  total: number;
}

const { sendEmail, chargePayment, refundPayment, shipOrder } =
  proxyActivities<typeof activities>({
    startToCloseTimeout: '30 seconds',
    retry: { maximumAttempts: 3 },
  });

export async function orderWorkflow(order: Order): Promise<void> {
  await sendEmail(order.customerEmail, 'Order received');

  const paymentId = await chargePayment(order.total);
  if (!paymentId) {
    await sendEmail(order.customerEmail, 'Payment failed');
    return;
  }

  try {
    await shipOrder(order.id);
  } catch (err) {
    // Compensate: the customer paid but we cannot ship.
    await refundPayment(paymentId);
    throw err;
  }

  await sendEmail(order.customerEmail, 'Order shipped');
}
