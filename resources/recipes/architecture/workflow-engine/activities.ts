// Stub activities for the Temporal order workflow.
// Replace the bodies with real integrations (email provider, payment gateway, carrier API).

export async function sendEmail(to: string, subject: string): Promise<void> {
  console.log(`[email] to=${to} subject="${subject}"`);
}

export async function chargePayment(amount: number): Promise<string> {
  console.log(`[payment] charging ${amount}`);
  return `pay_${Date.now()}`;
}

export async function refundPayment(paymentId: string): Promise<void> {
  console.log(`[payment] refunding ${paymentId}`);
}

export async function shipOrder(orderId: string): Promise<string> {
  console.log(`[shipping] order ${orderId}`);
  return `ship_${orderId}`;
}
