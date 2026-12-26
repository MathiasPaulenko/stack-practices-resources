import { login } from './lib/auth.js';
import { checkoutWrite } from './lib/endpoints.js';

const baseUrl = __ENV.BASE_URL || 'http://localhost:4010';
const user = {
  email: 'load.user01@example.test',
  password: 'load-test-password',
};

export const options = {
  scenarios: {
    degraded_checkout: {
      executor: 'constant-arrival-rate',
      exec: 'probeCheckout',
      rate: 2,
      timeUnit: '1s',
      duration: '5s',
      preAllocatedVUs: 2,
      maxVUs: 4,
    },
  },
  thresholds: {
    http_req_failed: ['rate===0'],
    'http_req_duration{endpoint:checkout_write}': ['p(95)<450'],
  },
};

export function setup() {
  return {
    token: login(baseUrl, user),
    runId: __ENV.RUN_ID || `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`,
  };
}

export function probeCheckout(data) {
  checkoutWrite(
    baseUrl,
    data.token,
    `${data.runId}-threshold-probe-${__VU}-${__ITER}`,
    1200 + __ITER,
  );
}
