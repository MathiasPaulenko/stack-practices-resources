import http from 'k6/http';
import { check } from 'k6';
import { appliedRequests, contractFailures } from './metrics.js';

function parseBody(res) {
  try {
    return res.json();
  } catch (_error) {
    return null;
  }
}

function finish(res, endpoint, expectedStatus, bodyIsValid) {
  const body = parseBody(res);
  const passed = check(res, {
    [`${endpoint} status`]: (r) => r.status === expectedStatus,
    [`${endpoint} contract`]: () => bodyIsValid(body),
  });

  appliedRequests[endpoint].add(1);
  if (!passed) {
    contractFailures[endpoint].add(1);
  }
  return res;
}

function writeParams(token, endpoint, key) {
  return {
    headers: {
      authorization: `Bearer ${token}`,
      'content-type': 'application/json',
      'idempotency-key': key,
    },
    tags: { endpoint },
  };
}

export function productList(baseUrl) {
  const res = http.get(`${baseUrl}/products`, {
    tags: { endpoint: 'product_list' },
  });
  return finish(
    res,
    'product_list',
    200,
    (body) => body && Array.isArray(body.products) && body.products.length === 20,
  );
}

export function productDetail(baseUrl, productId) {
  const res = http.get(`${baseUrl}/products/${productId}`, {
    tags: { endpoint: 'product_detail' },
  });
  return finish(
    res,
    'product_detail',
    200,
    (body) => body && body.id === productId && typeof body.sku === 'string',
  );
}

export function cartWrite(baseUrl, token, key, productId, quantity) {
  const res = http.post(
    `${baseUrl}/cart/items`,
    JSON.stringify({ productId, quantity }),
    writeParams(token, 'cart_write', key),
  );
  return finish(
    res,
    'cart_write',
    201,
    (body) => body && typeof body.writeId === 'string' && body.productId === productId,
  );
}

export function checkoutWrite(baseUrl, token, key, amountCents) {
  const res = http.post(
    `${baseUrl}/checkout`,
    JSON.stringify({ amountCents }),
    writeParams(token, 'checkout_write', key),
  );
  return finish(
    res,
    'checkout_write',
    201,
    (body) => body && typeof body.writeId === 'string' && body.amountCents === amountCents,
  );
}
