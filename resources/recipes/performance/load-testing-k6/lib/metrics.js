import { Counter } from 'k6/metrics';

export const appliedRequests = {
  product_list: new Counter('applied_product_list'),
  product_detail: new Counter('applied_product_detail'),
  cart_write: new Counter('applied_cart_write'),
  checkout_write: new Counter('applied_checkout_write'),
};

export const contractFailures = {
  product_list: new Counter('contract_failures_product_list'),
  product_detail: new Counter('contract_failures_product_detail'),
  cart_write: new Counter('contract_failures_cart_write'),
  checkout_write: new Counter('contract_failures_checkout_write'),
};
