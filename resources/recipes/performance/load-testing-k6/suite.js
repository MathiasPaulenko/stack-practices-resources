import { SharedArray } from 'k6/data';
import { login } from './lib/auth.js';
import { cartWrite, checkoutWrite, productDetail, productList } from './lib/endpoints.js';

const users = new SharedArray('load-test users', () =>
  open('./users.csv')
    .split(/\r?\n/)
    .slice(1)
    .filter(Boolean)
    .map((line) => {
      const [email, password] = line.split(',');
      return { email, password };
    }),
);

const mix = JSON.parse(open('./traffic-mix.json'));
const baseUrl = __ENV.BASE_URL || 'http://localhost:4010';

const execByTarget = {
  product_list: 'runProductList',
  product_detail: 'runProductDetail',
  cart_write: 'runCartWrite',
  checkout_write: 'runCheckoutWrite',
};

const scenarios = {};
const thresholds = {
  checks: ['rate===1'],
  http_req_failed: ['rate===0'],
  dropped_iterations: ['count==0'],
};

for (const [name, target] of Object.entries(mix.targets)) {
  scenarios[name] = {
    executor: 'constant-arrival-rate',
    exec: execByTarget[name],
    rate: target.ratePerSecond,
    timeUnit: '1s',
    duration: `${mix.durationSeconds}s`,
    preAllocatedVUs: target.preAllocatedVUs,
    maxVUs: target.maxVUs,
    tags: { endpoint: name },
  };
  thresholds[`http_req_duration{endpoint:${name}}`] = [`p(95)<${target.sloP95Ms}`];
  thresholds[`contract_failures_${name}`] = ['count==0'];
}

export const options = { scenarios, thresholds };

export function setup() {
  const tokens = {};
  for (const user of users) {
    tokens[user.email] = login(baseUrl, user);
  }
  return {
    tokens,
    runId: __ENV.RUN_ID || `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`,
  };
}

function tokenForIteration(data) {
  const user = users[(__VU + __ITER) % users.length];
  return data.tokens[user.email];
}

function productId() {
  return ((__VU + __ITER) % 20) + 1;
}

export function runProductList() {
  productList(baseUrl);
}

export function runProductDetail() {
  productDetail(baseUrl, productId());
}

export function runCartWrite(data) {
  const id = productId();
  cartWrite(
    baseUrl,
    tokenForIteration(data),
    `${data.runId}-cart-${__VU}-${__ITER}`,
    id,
    (id % 3) + 1,
  );
}

export function runCheckoutWrite(data) {
  checkoutWrite(
    baseUrl,
    tokenForIteration(data),
    `${data.runId}-checkout-${__VU}-${__ITER}`,
    900 + ((__VU + __ITER) % 20) * 137,
  );
}
