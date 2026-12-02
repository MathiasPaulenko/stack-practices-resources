import assert from 'node:assert/strict';
import { once } from 'node:events';
import type { AddressInfo } from 'node:net';
import test from 'node:test';
import WebSocket from 'ws';
import { createWebSocketAuthServer } from './server';
import { ticketServer } from './ticket-endpoint';

test('issues a bearer-authenticated ticket that the WebSocket handshake accepts', async (t) => {
  const wsServer = createWebSocketAuthServer({ port: 0 });
  await once(wsServer.wss, 'listening');
  t.after(() => wsServer.close());

  await new Promise<void>((resolve) => {
    ticketServer.listen(0, '127.0.0.1', resolve);
  });
  t.after(() => new Promise<void>((resolve, reject) => {
    ticketServer.close((error) => {
      if (error) reject(error);
      else resolve();
    });
  }));

  const ticketPort = (ticketServer.address() as AddressInfo).port;
  const response = await fetch(`http://127.0.0.1:${ticketPort}/api/ws-ticket`, {
    headers: { Authorization: 'Bearer jwt_access-token' },
  });
  assert.equal(response.status, 200);
  assert.equal(response.headers.get('cache-control'), 'no-store');

  const body = (await response.json()) as { ticket: string };
  const wsPort = (wsServer.wss.address() as AddressInfo).port;
  const ws = await new Promise<WebSocket>((resolve, reject) => {
    const socket = new WebSocket(`ws://127.0.0.1:${wsPort}`, [`ticket.${body.ticket}`], {
      origin: 'http://localhost:3000',
    });
    socket.once('open', () => resolve(socket));
    socket.once('error', reject);
  });

  assert.equal(ws.protocol, `ticket.${body.ticket}`);
  ws.close();
  await once(ws, 'close');
});
