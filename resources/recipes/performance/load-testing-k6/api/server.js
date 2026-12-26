const http = require('node:http');
const fs = require('node:fs');
const { URL } = require('node:url');

const PORT = Number(process.env.PORT || 4010);
const usersPath = fs.existsSync('/app/users.csv') ? '/app/users.csv' : require('node:path').join(__dirname, '..', 'users.csv');
const users = fs
  .readFileSync(usersPath, 'utf8')
  .trim()
  .split('\n')
  .slice(1)
  .map((line) => {
    const [email, password] = line.split(',');
    return { email, password, token: `token-${email}` };
  });

const products = Array.from({ length: 20 }, (_, index) => ({
  id: index + 1,
  sku: `SKU-${String(index + 1).padStart(3, '0')}`,
  name: `Load test product ${index + 1}`,
  priceCents: 900 + index * 137,
}));

const state = {
  writes: [],
  writeAttempts: [],
  sequence: 0,
  degradeCheckout: false,
};

const latencyMs = {
  productList: 25,
  productDetail: 35,
  cartWrite: 50,
  checkoutWrite: 80,
  checkoutDegraded: 650,
};

function wait(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function send(res, status, body) {
  const payload = JSON.stringify(body);
  res.writeHead(status, {
    'content-type': 'application/json',
    'content-length': Buffer.byteLength(payload),
  });
  res.end(payload);
}

function readJson(req) {
  return new Promise((resolve, reject) => {
    let raw = '';
    req.on('data', (chunk) => {
      raw += chunk;
      if (raw.length > 1024 * 1024) {
        reject(new Error('request body too large'));
        req.destroy();
      }
    });
    req.on('end', () => {
      if (!raw) {
        resolve({});
        return;
      }
      try {
        resolve(JSON.parse(raw));
      } catch (error) {
        reject(error);
      }
    });
    req.on('error', reject);
  });
}

function userFromToken(req) {
  const header = req.headers.authorization || '';
  const token = header.startsWith('Bearer ') ? header.slice('Bearer '.length) : '';
  return users.find((user) => user.token === token) || null;
}

function writeCounts() {
  return state.writes.reduce((counts, write) => {
    counts[write.type] = (counts[write.type] || 0) + 1;
    return counts;
  }, {});
}

function recordWrite(type, user, key, payload) {
  if (!key || typeof key !== 'string') {
    return { status: 400, body: { error: 'idempotency_key_required' } };
  }

  const existing = state.writes.find((write) => write.type === type && write.idempotencyKey === key);
  if (existing) {
    if (existing.user !== user.email) {
      state.writeAttempts.push({
        type,
        user: user.email,
        idempotencyKey: key,
        outcome: 'cross_user_conflict',
      });
      return { status: 409, body: { error: 'idempotency_key_owned_by_another_user' } };
    }
    state.writeAttempts.push({
      type,
      user: user.email,
      idempotencyKey: key,
      outcome: 'deduplicated',
    });
    return {
      status: 200,
      body: { ...existing.response, deduplicated: true },
    };
  }

  state.writeAttempts.push({
    type,
    user: user.email,
    idempotencyKey: key,
    outcome: 'created',
  });
  state.sequence += 1;
  const writeId = `write-${String(state.sequence).padStart(6, '0')}`;
  const response = {
    writeId,
    type,
    user: user.email,
    deduplicated: false,
    ...payload,
  };
  state.writes.push({
    writeId,
    type,
    user: user.email,
    idempotencyKey: key,
    response,
  });
  return { status: 201, body: response };
}

async function handle(req, res) {
  const url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
  const path = url.pathname;

  if (req.method === 'GET' && path === '/health') {
    send(res, 200, { ok: true });
    return;
  }

  if (req.method === 'POST' && path === '/login') {
    const body = await readJson(req);
    const user = users.find((entry) => entry.email === body.email && entry.password === body.password);
    if (!user) {
      send(res, 401, { error: 'invalid_credentials' });
      return;
    }
    send(res, 200, { accessToken: user.token, tokenType: 'Bearer' });
    return;
  }

  if (req.method === 'GET' && path === '/products') {
    await wait(latencyMs.productList);
    send(res, 200, { products });
    return;
  }

  const productMatch = path.match(/^\/products\/(\d+)$/);
  if (req.method === 'GET' && productMatch) {
    await wait(latencyMs.productDetail);
    const product = products.find((entry) => entry.id === Number(productMatch[1]));
    if (!product) {
      send(res, 404, { error: 'product_not_found' });
      return;
    }
    send(res, 200, product);
    return;
  }

  if ((req.method === 'POST' && path === '/cart/items') || (req.method === 'POST' && path === '/checkout')) {
    const user = userFromToken(req);
    if (!user) {
      send(res, 401, { error: 'authentication_required' });
      return;
    }

    const body = await readJson(req);
    const key = req.headers['idempotency-key'];

    if (path === '/cart/items') {
      await wait(latencyMs.cartWrite);
      const productId = Number(body.productId);
      const quantity = Number(body.quantity);
      if (!products.some((product) => product.id === productId) || quantity < 1 || quantity > 5) {
        send(res, 422, { error: 'invalid_cart_item' });
        return;
      }
      const result = recordWrite('cart_write', user, key, { productId, quantity });
      send(res, result.status, result.body);
      return;
    }

    await wait(state.degradeCheckout ? latencyMs.checkoutDegraded : latencyMs.checkoutWrite);
    const amountCents = Number(body.amountCents);
    if (!Number.isInteger(amountCents) || amountCents < 100 || amountCents > 10000) {
      send(res, 422, { error: 'invalid_checkout_amount' });
      return;
    }
    const result = recordWrite('checkout_write', user, key, { amountCents });
    send(res, result.status, result.body);
    return;
  }

  if (req.method === 'GET' && path === '/__state') {
    send(res, 200, {
      writeCounts: writeCounts(),
      writes: state.writes,
      writeAttempts: state.writeAttempts,
      degradeCheckout: state.degradeCheckout,
    });
    return;
  }

  if (req.method === 'POST' && path === '/__reset') {
    state.writes = [];
    state.writeAttempts = [];
    state.sequence = 0;
    state.degradeCheckout = false;
    send(res, 200, { ok: true });
    return;
  }

  if (req.method === 'POST' && path === '/__control/degrade-checkout') {
    const body = await readJson(req);
    state.degradeCheckout = Boolean(body.enabled);
    send(res, 200, { degradeCheckout: state.degradeCheckout });
    return;
  }

  send(res, 404, { error: 'not_found' });
}

const server = http.createServer((req, res) => {
  handle(req, res).catch((error) => {
    send(res, 500, { error: 'internal_error', message: error.message });
  });
});

server.listen(PORT, '0.0.0.0', () => {
  console.log(`load-test practice API listening on ${PORT}`);
});
