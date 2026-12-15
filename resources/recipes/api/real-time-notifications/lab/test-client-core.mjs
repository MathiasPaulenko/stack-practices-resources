import assert from 'node:assert/strict';
import { createNotificationClient } from '../client-core.mjs';

class MemoryStorage {
  constructor() {
    this.values = new Map();
  }

  getItem(key) {
    return this.values.has(key) ? this.values.get(key) : null;
  }

  setItem(key, value) {
    this.values.set(key, String(value));
  }

  removeItem(key) {
    this.values.delete(key);
  }
}

const sockets = [];
class FakeWebSocket {
  constructor(url) {
    this.url = url;
    sockets.push(this);
  }

  close() {
    this.readyState = 3;
  }
}

const events = [];
const storage = new MemoryStorage();
const fetchCalls = [];
const fetchImpl = async (url, options) => {
  fetchCalls.push({ url, options });
  return {
    ok: true,
    json: async () => ({ id: 'n1' }),
  };
};

const client = createNotificationClient({
  target: 'room:test',
  user: 'alice',
  baseUrl: 'http://server-a.test',
  storage,
  fetchImpl,
  WebSocketImpl: FakeWebSocket,
  onEvent: (event) => events.push(event),
});

client.connect();
assert.equal(sockets.length, 1);
assert.equal(sockets[0].url, 'http://server-a.test/ws?target=room%3Atest&user=alice'.replace('http', 'ws'));
sockets[0].onopen();

const notification = {
  type: 'notification',
  id: 'n1',
  target: 'room:test',
  kind: 'browser-test',
  text: 'hello',
  ts: '2026-05-05T00:00:00.000Z',
  instance: 'test',
};
sockets[0].onmessage({ data: JSON.stringify(notification) });
sockets[0].onmessage({ data: JSON.stringify(notification) });
assert.equal(events.filter((event) => event.type === 'notification').length, 1);
assert.equal(events.filter((event) => event.type === 'duplicate-ignored').length, 1);
assert.equal(storage.getItem('notifications:room:test:lastSeen'), 'n1');

sockets[0].onclose({ code: 1006 });
await new Promise((resolve) => setTimeout(resolve, 700));
assert.equal(sockets.length, 2);
assert.match(sockets[1].url, /lastSeen=n1/);

await client.publish('hello');
assert.equal(fetchCalls.length, 1);
assert.equal(fetchCalls[0].url, 'http://server-a.test/notify');

client.close();
console.log('client-core: cursor, dedupe, reconnect, and publish smoke checks passed');
