import { login } from './lib/auth.js';
import { cartWrite, checkoutWrite, productDetail, productList } from './lib/endpoints.js';

const baseUrl = __ENV.BASE_URL || 'http://localhost:4010';
const user = {
  email: 'load.user01@example.test',
  password: 'load-test-password',
};

export const options = {
  vus: 1,
  iterations: 1,
  thresholds: {
    checks: ['rate===1'],
    http_req_failed: ['rate===0'],
    http_req_duration: ['max<1000'],
  },
};

export function setup() {
  return {
    token: login(baseUrl, user),
    runId: __ENV.RUN_ID || `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`,
  };
}

export default function (data) {
  productList(baseUrl);
  productDetail(baseUrl, 1);
  cartWrite(baseUrl, data.token, `${data.runId}-smoke-cart-${__VU}-${__ITER}`, 1, 1);
  checkoutWrite(baseUrl, data.token, `${data.runId}-smoke-checkout-${__VU}-${__ITER}`, 900);
}
