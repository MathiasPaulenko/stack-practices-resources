/** Shared domain types, identical in both variants. */
export interface Customer {
  name: string;
  email?: string;
  phone?: string;
  coupon?: string;
}

export interface Item {
  price: number;
  qty: number;
}

export function round2(value: number): number {
  return Math.round(value * 100) / 100;
}
