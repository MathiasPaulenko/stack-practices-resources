import assert from 'node:assert/strict';
import test from 'node:test';
import { connectWebSocket } from './client';

test('requests the ticket with the bearer access token', async (t) => {
  const fetchMock = t.mock.method(globalThis, 'fetch', async () =>
    Response.json({ error: 'unauthorized' }, { status: 401 }),
  );

  await assert.rejects(
    connectWebSocket('wss://example.test/realtime', 'access-token-123', () => {}),
    /ticket request failed/,
  );

  assert.equal(fetchMock.mock.calls.length, 1);
  const [url, init] = fetchMock.mock.calls[0].arguments;
  assert.equal(url, '/api/ws-ticket');
  assert.equal(new Headers(init?.headers).get('authorization'), 'Bearer access-token-123');
  assert.equal(init?.credentials, undefined);
});

class FakeWebSocket {
  static instances: FakeWebSocket[] = [];

  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;

  constructor(
    public readonly url: string,
    public readonly protocols?: string[],
  ) {
    FakeWebSocket.instances.push(this);
  }

  emitOpen() {
    this.onopen?.();
  }

  emitClose(code: number) {
    this.onclose?.({ code });
  }
}

async function flushMicrotasks() {
  for (let i = 0; i < 10; i += 1) {
    await Promise.resolve();
  }
}

test('resets reconnect backoff after a successful connection', async (t) => {
  const originalWebSocket = globalThis.WebSocket;
  FakeWebSocket.instances = [];
  globalThis.WebSocket = FakeWebSocket as unknown as typeof WebSocket;
  t.after(() => {
    globalThis.WebSocket = originalWebSocket;
  });
  t.mock.timers.enable({ apis: ['setTimeout'], now: 0 });
  t.mock.method(globalThis, 'fetch', async () => Response.json({ ticket: 'ticket-1' }));

  await connectWebSocket('wss://example.test/realtime', 'access-token-123', () => {});
  const first = FakeWebSocket.instances[0];
  first.emitOpen();
  first.emitClose(1006);

  t.mock.timers.tick(1_000);
  await flushMicrotasks();
  assert.equal(FakeWebSocket.instances.length, 2);

  FakeWebSocket.instances[1].emitClose(1006);
  t.mock.timers.tick(2_000);
  await flushMicrotasks();
  assert.equal(FakeWebSocket.instances.length, 3);

  FakeWebSocket.instances[2].emitOpen();
  FakeWebSocket.instances[2].emitClose(1006);
  t.mock.timers.tick(999);
  await flushMicrotasks();
  assert.equal(FakeWebSocket.instances.length, 3);

  t.mock.timers.tick(1);
  await flushMicrotasks();
  assert.equal(FakeWebSocket.instances.length, 4);
});

test('keeps retrying when ticket refresh fails during reconnect', async (t) => {
  const originalWebSocket = globalThis.WebSocket;
  FakeWebSocket.instances = [];
  globalThis.WebSocket = FakeWebSocket as unknown as typeof WebSocket;
  t.after(() => {
    globalThis.WebSocket = originalWebSocket;
  });
  t.mock.timers.enable({ apis: ['setTimeout'], now: 0 });

  let fetchCalls = 0;
  t.mock.method(globalThis, 'fetch', async () => {
    fetchCalls += 1;
    if (fetchCalls === 2) {
      return Response.json({ error: 'ticket endpoint unavailable' }, { status: 500 });
    }
    return Response.json({ ticket: `ticket-${fetchCalls}` });
  });

  await connectWebSocket('wss://example.test/realtime', 'access-token-123', () => {});
  FakeWebSocket.instances[0].emitOpen();
  FakeWebSocket.instances[0].emitClose(1006);

  t.mock.timers.tick(1_000);
  await flushMicrotasks();
  assert.equal(fetchCalls, 2);
  assert.equal(FakeWebSocket.instances.length, 1);

  t.mock.timers.tick(2_000);
  await flushMicrotasks();
  assert.equal(fetchCalls, 3);
  assert.equal(FakeWebSocket.instances.length, 2);
});

test('stops reconnecting when the ticket endpoint rejects the access token', async (t) => {
  const originalWebSocket = globalThis.WebSocket;
  FakeWebSocket.instances = [];
  globalThis.WebSocket = FakeWebSocket as unknown as typeof WebSocket;
  t.after(() => {
    globalThis.WebSocket = originalWebSocket;
  });
  t.mock.timers.enable({ apis: ['setTimeout'], now: 0 });

  let fetchCalls = 0;
  t.mock.method(globalThis, 'fetch', async () => {
    fetchCalls += 1;
    if (fetchCalls === 1) return Response.json({ ticket: 'ticket-1' });
    return Response.json({ error: 'invalid token' }, { status: 401 });
  });

  await connectWebSocket('wss://example.test/realtime', 'expired-access-token', () => {});
  FakeWebSocket.instances[0].emitOpen();
  FakeWebSocket.instances[0].emitClose(1006);

  t.mock.timers.tick(1_000);
  await flushMicrotasks();
  assert.equal(fetchCalls, 2);

  t.mock.timers.tick(30_000);
  await flushMicrotasks();
  assert.equal(fetchCalls, 2);
  assert.equal(FakeWebSocket.instances.length, 1);
});

test('does not reconnect after a normal close', async (t) => {
  const originalWebSocket = globalThis.WebSocket;
  FakeWebSocket.instances = [];
  globalThis.WebSocket = FakeWebSocket as unknown as typeof WebSocket;
  t.after(() => {
    globalThis.WebSocket = originalWebSocket;
  });
  t.mock.timers.enable({ apis: ['setTimeout'], now: 0 });
  t.mock.method(globalThis, 'fetch', async () => Response.json({ ticket: 'ticket-1' }));

  await connectWebSocket('wss://example.test/realtime', 'access-token-123', () => {});
  FakeWebSocket.instances[0].emitOpen();
  FakeWebSocket.instances[0].emitClose(1000);

  t.mock.timers.tick(30_000);
  await flushMicrotasks();
  assert.equal(FakeWebSocket.instances.length, 1);
});

