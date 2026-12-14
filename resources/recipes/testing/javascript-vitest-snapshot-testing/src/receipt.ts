type ReceiptInput = {
  subtotal: number;
  taxRate: number;
};

export type Receipt = {
  id: string;
  createdAt: string;
  subtotal: number;
  tax: number;
  total: number;
};

function roundMoney(value: number): number {
  return Math.round(value * 100) / 100;
}

export function buildReceipt(
  { subtotal, taxRate }: ReceiptInput,
  now = new Date(),
  random = Math.random,
): Receipt {
  const tax = roundMoney(subtotal * taxRate);

  return {
    id: `rcpt_${random().toString(36).slice(2, 10)}`,
    createdAt: now.toISOString(),
    subtotal,
    tax,
    total: roundMoney(subtotal + tax),
  };
}
