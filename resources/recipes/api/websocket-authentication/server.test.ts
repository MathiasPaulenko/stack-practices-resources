import assert from 'node:assert/strict';
import { once } from 'node:events';
import { connect } from 'node:net';
import type { AddressInfo } from 'node:net';
import test from 'node:test';
import WebSocket from 'ws';
import { issueTicket } from './auth';
import { createWebSocketAuthServer } from './server';

const ORIGIN = 'http://localhost:3000';

async function startServer(options: { heartbeatIntervalMs?: number } = {}) {
  const server = createWebSocketAuthServer({
    port: 0,
    heartbeatIntervalMs: options.heartbeatIntervalMs ?? 1_000,
  });
  await once(server.wss, 'listening');
  const address = server.wss.address() as AddressInfo;

  return {
    ...server,
    port: address.port,
    url: `ws://127.0.0.1:${address.port}`,
  };
}

test('rejects invalid tickets before the upgrade completes', async (t) => {
  const server = await startServer();
  t.after(() => server.close());

  let connections = 0;
  server.wss.on('connection', () => {
    connections += 1;
  });

  const attempt = new Promise<WebSocket>((resolve, reject) => {
    const ws = new WebSocket(server.url, ['ticket.invalid'], { origin: ORIGIN });
    ws.once('open', () => resolve(ws));
    ws.once('error', reject);
  });

  await assert.rejects(attempt, /Unexpected server response: 401/);
  assert.equal(connections, 0);
});

test('rejects disallowed origins before the upgrade completes', async (t) => {
  const server = await startServer();
  t.after(() => server.close());

  let connections = 0;
  server.wss.on('connection', () => {
    connections += 1;
  });

  const tokenExp = Math.floor(Date.now() / 1000) + 3_600;
  const ticket = issueTicket('user-origin', tokenExp);
  const attempt = new Promise<WebSocket>((resolve, reject) => {
    const ws = new WebSocket(server.url, [`ticket.${ticket}`], { origin: 'https://evil.example.com' });
    ws.once('open', () => resolve(ws));
    ws.once('error', reject);
  });

  await assert.rejects(attempt, /Unexpected server response: 403/);
  assert.equal(connections, 0);
});

test('rejects long-lived tokens sent through the query string', async (t) => {
  const server = await startServer();
  t.after(() => server.close());

  const attempt = new Promise<WebSocket>((resolve, reject) => {
    const ws = new WebSocket(`${server.url}/?ticket=jwt_long-lived`, { origin: ORIGIN });
    ws.once('open', () => resolve(ws));
    ws.once('error', reject);
  });

  await assert.rejects(attempt, /Unexpected server response: 401/);
});

test('rejects long-lived tokens even when wrapped in the ticket subprotocol', async (t) => {
  const server = await startServer();
  t.after(() => server.close());

  const attempt = new Promise<WebSocket>((resolve, reject) => {
    const ws = new WebSocket(server.url, ['ticket.jwt_long-lived'], { origin: ORIGIN });
    ws.once('open', () => resolve(ws));
    ws.once('error', reject);
  });

  await assert.rejects(attempt, /Unexpected server response: 401/);
});

test('rejects tickets whose access token expired before the handshake', async (t) => {
  const server = await startServer();
  t.after(() => server.close());

  const expiredToken = Math.floor(Date.now() / 1000) - 1;
  const ticket = issueTicket('user-expired-token', expiredToken);
  const attempt = new Promise<WebSocket>((resolve, reject) => {
    const ws = new WebSocket(server.url, [`ticket.${ticket}`], { origin: ORIGIN });
    ws.once('open', () => resolve(ws));
    ws.once('error', reject);
  });

  await assert.rejects(attempt, /Unexpected server response: 401/);
});

test('accepts a valid ticket during the handshake and returns its subprotocol', async (t) => {
  const server = await startServer();
  t.after(() => server.close());

  const tokenExp = Math.floor(Date.now() / 1000) + 3_600;
  const ticket = issueTicket('user-valid', tokenExp);
  const ws = await new Promise<WebSocket>((resolve, reject) => {
    const socket = new WebSocket(server.url, [`ticket.${ticket}`], { origin: ORIGIN });
    socket.once('open', () => resolve(socket));
    socket.once('error', reject);
  });

  assert.equal(ws.protocol, `ticket.${ticket}`);
  ws.close();
  await once(ws, 'close');
});

test('consumes tickets so they cannot be replayed', async (t) => {
  const server = await startServer();
  t.after(() => server.close());

  const tokenExp = Math.floor(Date.now() / 1000) + 3_600;
  const ticket = issueTicket('user-single-use', tokenExp);
  const ws = await new Promise<WebSocket>((resolve, reject) => {
    const socket = new WebSocket(server.url, [`ticket.${ticket}`], { origin: ORIGIN });
    socket.once('open', () => resolve(socket));
    socket.once('error', reject);
  });
  ws.close();
  await once(ws, 'close');

  const replay = new Promise<WebSocket>((resolve, reject) => {
    const socket = new WebSocket(server.url, [`ticket.${ticket}`], { origin: ORIGIN });
    socket.once('open', () => resolve(socket));
    socket.once('error', reject);
  });

  await assert.rejects(replay, /Unexpected server response: 401/);
});

test('keeps the access token expiry for post-connect revalidation', async (t) => {
  const server = await startServer();
  t.after(() => server.close());

  const accessTokenExp = Math.floor(Date.now() / 1000) + 3_600;
  const ticket = issueTicket('user-long-lived', accessTokenExp);
  let tokenExpiresAt: number | undefined;
  server.wss.on('connection', (socket) => {
    tokenExpiresAt = (socket as WebSocket & { tokenExpiresAt?: number }).tokenExpiresAt;
  });

  const ws = await new Promise<WebSocket>((resolve, reject) => {
    const socket = new WebSocket(server.url, [`ticket.${ticket}`], { origin: ORIGIN });
    socket.once('open', () => resolve(socket));
    socket.once('error', reject);
  });

  assert.equal(tokenExpiresAt, accessTokenExp * 1000);
  ws.close();
  await once(ws, 'close');
});


test('rejects malformed room messages without crashing', async (t) => {
  const server = await startServer();
  t.after(() => server.close());

  const tokenExp = Math.floor(Date.now() / 1000) + 3_600;
  const ticket = issueTicket('user-malformed', tokenExp);
  const ws = await new Promise<WebSocket>((resolve, reject) => {
    const socket = new WebSocket(server.url, [`ticket.${ticket}`], { origin: ORIGIN });
    socket.once('open', () => resolve(socket));
    socket.once('error', reject);
  });

  const joined = new Promise<void>((resolve, reject) => {
    const timeout = setTimeout(() => reject(new Error('timed out waiting for joined')), 500);
    ws.on('message', (data) => {
      const message = JSON.parse(data.toString()) as { type: string; message?: string };
      if (message.type === 'error') {
        assert.equal(message.message, 'Malformed message');
      }
      if (message.type === 'joined') {
        clearTimeout(timeout);
        resolve();
      }
    });
  });

  ws.send('null');
  ws.send(JSON.stringify({ type: 'join', room: 'lobby' }));
  await joined;

  ws.close();
  await once(ws, 'close');
});

test('rate limits messages per user', async (t) => {
  const server = await startServer();
  t.after(() => server.close());

  const tokenExp = Math.floor(Date.now() / 1000) + 3_600;
  const ticket = issueTicket('user-rate-limited', tokenExp);
  const ws = await new Promise<WebSocket>((resolve, reject) => {
    const socket = new WebSocket(server.url, [`ticket.${ticket}`], { origin: ORIGIN });
    socket.once('open', () => resolve(socket));
    socket.once('error', reject);
  });

  const rateLimited = new Promise<void>((resolve, reject) => {
    const timeout = setTimeout(() => reject(new Error('timed out waiting for rate limit')), 500);
    ws.on('message', (data) => {
      const message = JSON.parse(data.toString()) as { type: string; message?: string };
      if (message.type === 'error' && message.message === 'Rate limit exceeded') {
        clearTimeout(timeout);
        resolve();
      }
    });
  });

  ws.send(JSON.stringify({ type: 'join', room: 'rate-limit-room' }));
  for (let i = 0; i < 60; i += 1) {
    ws.send(JSON.stringify({ type: 'message', room: 'rate-limit-room', payload: i }));
  }

  await rateLimited;
  ws.close();
  await once(ws, 'close');
});

test('closes connections that send oversized messages', async (t) => {
  const server = await startServer();
  t.after(() => server.close());

  const tokenExp = Math.floor(Date.now() / 1000) + 3_600;
  const ticket = issueTicket('user-oversized', tokenExp);
  const ws = await new Promise<WebSocket>((resolve, reject) => {
    const socket = new WebSocket(server.url, [`ticket.${ticket}`], { origin: ORIGIN });
    socket.once('open', () => resolve(socket));
    socket.once('error', reject);
  });

  const closed = new Promise<number>((resolve) => {
    ws.once('close', (code) => resolve(code));
  });
  ws.send(Buffer.alloc(17 * 1024, 97));

  const code = await Promise.race([
    closed,
    new Promise<number>((resolve) => {
      setTimeout(() => resolve(0), 500);
    }),
  ]);
  assert.equal(code, 1009);
});

test('terminates connections that stop answering pings', async (t) => {
  const server = await startServer({ heartbeatIntervalMs: 40 });
  t.after(() => server.close());

  const tokenExp = Math.floor(Date.now() / 1000) + 3_600;
  const ticket = issueTicket('silent-user', tokenExp);
  const socket = connect(server.port, '127.0.0.1');
  await once(socket, 'connect');

  socket.write(
    [
      'GET / HTTP/1.1',
      `Host: 127.0.0.1:${server.port}`,
      'Upgrade: websocket',
      'Connection: Upgrade',
      'Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==',
      'Sec-WebSocket-Version: 13',
      `Sec-WebSocket-Protocol: ticket.${ticket}`,
      `Origin: ${ORIGIN}`,
      '',
      '',
    ].join('\r\n'),
  );

  const response = await new Promise<string>((resolve, reject) => {
    let headers = '';
    const onData = (chunk: Buffer) => {
      headers += chunk.toString('latin1');
      if (headers.includes('\r\n\r\n')) {
        socket.off('data', onData);
        socket.off('error', reject);
        resolve(headers);
      }
    };
    socket.on('data', onData);
    socket.once('error', reject);
  });

  assert.match(response, /^HTTP\/1\.1 101/);

  const closed = await Promise.race([
    once(socket, 'close').then(() => true),
    new Promise<false>((resolve) => {
      setTimeout(() => resolve(false), 500);
    }),
  ]);

  assert.equal(closed, true);
  socket.destroy();
});
