export function shippingCost(total, express = false) {
  if (total < 0) {
    throw new Error('total must be positive');
  }
  if (express) {
    if (total >= 100) {
      return 0;
    }
    return 12;
  }
  if (total >= 50) {
    return 0;
  }
  return 5;
}
