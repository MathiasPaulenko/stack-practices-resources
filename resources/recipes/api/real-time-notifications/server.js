const http = require('http');
const fs = require('fs');
const path = require('path');
const { randomUUID } = require('crypto');
const Redis = require('ioredis');
const { WebSocketServer } = require('ws');
const { replayPlan, LocalDelivery } = require('./contract');

const PORT = Number(process.env.PORT || 8000);
const REDIS_URL = process.env.REDIS_URL || 'redis://127.0.0.1:6379';
const INSTANCE = process.env.INSTANCE || `node-${process.pid}`;
const REPLAY = process.env.REPLAY !== 'false';
const CHANNEL = 'notifications';
const RETAINED_MESSAGES = Number(process.env.RETAINED_MESSAGES || 20);

const publisher = new Redis(REDIS_URL);
const subscriber = new Redis(REDIS_URL);
const registry = new LocalDelivery();
const clientHtml = fs.readFileSync(path.join(__dirname, 'client.html'));
const clientCore = fs.readFileSync(path.join(__dirname, 'client-core.mjs'));

function validTarget(target) {
  return typeof target === 'string' && /^(room|user|ephemeral):[A-Za-z0-9_.-]{1,80}$/.test(target);
}

function streamKey(target) {
  return `notifications:${target}`;
}

function parseBody(req) {
  return new Promise((resolve, reject) => {
    let body = '';
    req.on('data', (chunk) => {
      body += chunk;
      if (body.length > 16_384) {
        reject(new Error('body too large'));
        req.destroy();
      }
    });
    req.on('end', () => {
      try {
        resolve(body ? JSON.parse(body) : {});
      } catch {
        reject(new Error('invalid JSON'));
      }
    });
    req.on('error', reject);
  });
}

function sendJson(res, status, value) {
  const body = JSON.stringify(value);
  res.writeHead(status, {
    'content-type': 'application/json',
    'content-length': Buffer.byteLength(body),
  });
  res.end(body);
}

async function publishNotification(input) {
  const target = input.target;
  const text = String(input.text || '').slice(0, 1000);
  const kind = String(input.type || 'info').slice(0, 40);
  if (!validTarget(target) || !text) throw new Error('target and non-empty text are required');

  const durable = REPLAY && !target.startsWith('ephemeral:');
  const draft = {
    type: 'notification',
    id: durable ? null : `live-${INSTANCE}-${randomUUID()}`,
    target,
    kind,
    text,
    ts: Date.now(),
    instance: INSTANCE,
  };

  if (durable) {
    const id = await publisher.xadd(
      streamKey(target),
      'MAXLEN', String(RETAINED_MESSAGES),
      '*',
      'target', target,
      'kind', kind,
      'text', text,
      'ts', String(draft.ts),
      'instance', INSTANCE,
    );
    draft.id = id;
  }

  const encoded = JSON.stringify(draft);
  await publisher.publish(CHANNEL, encoded);
  return draft;
}

async function readStreamEntries(target) {
  const rows = await publisher.xrange(streamKey(target), '-', '+');
  const entries = [];
  for (const [id, fields] of rows) {
    const values = {};
    for (let index = 0; index < fields.length; index += 2) {
      values[fields[index]] = fields[index + 1];
    }
    entries.push({
      type: 'notification',
      id,
      target: values.target,
      kind: values.kind,
      text: values.text,
      ts: Number(values.ts),
      instance: values.instance,
    });
  }
  return entries;
}

async function sendReplay(ws, target, lastSeen) {
  const entries = await readStreamEntries(target);
  const plan = replayPlan(entries, lastSeen);
  if (plan.status === 'gap') {
    ws.send(JSON.stringify({ type: 'gap', reason: plan.reason, target }));
    return;
  }
  for (const entry of plan.entries) {
    ws.send(JSON.stringify(entry));
  }
}

const server = http.createServer(async (req, res) => {
  try {
    if (req.method === 'GET' && req.url === '/health') {
      try {
        await publisher.ping();
        sendJson(res, 200, { ok: true, instance: INSTANCE, replay: REPLAY });
      } catch {
        sendJson(res, 503, { ok: false, instance: INSTANCE, replay: REPLAY, error: 'redis unavailable' });
      }
      return;
    }
    if (req.method === 'GET' && req.url === '/') {
      res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' });
      res.end(clientHtml);
      return;
    }
    if (req.method === 'GET' && req.url === '/client-core.mjs') {
      res.writeHead(200, { 'content-type': 'text/javascript; charset=utf-8' });
      res.end(clientCore);
      return;
    }
    if (req.method === 'POST' && req.url === '/notify') {
      const input = await parseBody(req);
      const message = await publishNotification(input);
      sendJson(res, 202, message);
      return;
    }
    sendJson(res, 404, { error: 'not found' });
  } catch (error) {
    sendJson(res, 400, { error: error.message });
  }
});

const wss = new WebSocketServer({ noServer: true });

server.on('upgrade', (req, socket, head) => {
  const url = new URL(req.url, `http://${req.headers.host}`);
  if (url.pathname !== '/ws') {
    socket.destroy();
    return;
  }
  wss.handleUpgrade(req, socket, head, (ws) => {
    wss.emit('connection', ws, req, url);
  });
});

wss.on('connection', async (ws, req, url) => {
  const target = url.searchParams.get('target') || 'room:orders';
  const user = url.searchParams.get('user') || 'anonymous';
  const lastSeen = url.searchParams.get('lastSeen');

  if (!validTarget(target) || (target.startsWith('user:') && target !== `user:${user}`)) {
    ws.close(4403, 'target not allowed for this user');
    return;
  }

  registry.join(target, ws);
  ws.send(JSON.stringify({ type: 'connected', instance: INSTANCE, target }));

  if (REPLAY && lastSeen && !target.startsWith('ephemeral:')) {
    try {
      await sendReplay(ws, target, lastSeen);
    } catch {
      ws.close(1011, 'replay failed');
      return;
    }
  }

  ws.on('close', () => registry.leave(target, ws));
  ws.on('error', () => registry.leave(target, ws));
});

setInterval(() => {
  for (const sockets of registry.targets.values()) {
    for (const socket of sockets) {
      if (socket.readyState === socket.OPEN) socket.ping();
    }
  }
}, 25_000).unref();

subscriber.subscribe(CHANNEL).then(() => {
  server.listen(PORT, () => {
    console.log(`${INSTANCE} listening on ${PORT}`);
  });
});

subscriber.on('message', (channel, encoded) => {
  if (channel !== CHANNEL) return;
  try {
    const message = JSON.parse(encoded);
    registry.deliver(message.target, encoded, (socket, payload) => {
      if (socket.readyState !== socket.OPEN) throw new Error('socket closed');
      socket.send(payload);
    });
  } catch {
    // A malformed pub/sub frame must not kill the instance.
  }
});

process.on('SIGTERM', async () => {
  server.close();
  await publisher.quit();
  await subscriber.quit();
  process.exit(0);
});
