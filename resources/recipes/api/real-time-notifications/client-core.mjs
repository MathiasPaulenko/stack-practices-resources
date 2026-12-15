export function createNotificationClient({
  target,
  user,
  baseUrl = window.location.origin,
  storage = window.localStorage,
  fetchImpl = window.fetch.bind(window),
  WebSocketImpl = window.WebSocket,
  onEvent = () => {},
}) {
  let socket;
  let manuallyClosed = true;
  let reconnectAttempts = 0;
  let reconnectTimer;

  const cursorKey = (suffix) => `notifications:${target}:${suffix}`;

  function seenIds() {
    return new Set(JSON.parse(storage.getItem(cursorKey('seen')) || '[]'));
  }

  function remember(id) {
    const seen = seenIds();
    seen.add(id);
    storage.setItem(cursorKey('seen'), JSON.stringify([...seen].slice(-200)));
    storage.setItem(cursorKey('lastSeen'), id);
  }

  function clearCursor() {
    storage.removeItem(cursorKey('seen'));
    storage.removeItem(cursorKey('lastSeen'));
  }

  function open() {
    const params = new URLSearchParams({ target, user });
    const lastSeen = storage.getItem(cursorKey('lastSeen'));
    if (lastSeen) params.set('lastSeen', lastSeen);
    const wsBase = baseUrl.replace(/^http/, 'ws');
    socket = new WebSocketImpl(`${wsBase}/ws?${params}`);

    socket.onopen = () => {
      reconnectAttempts = 0;
      onEvent({ type: 'client-connected', target, lastSeen });
    };

    socket.onmessage = (event) => {
      const message = JSON.parse(event.data);
      if (message.type !== 'notification') {
        onEvent(message);
        return;
      }
      if (seenIds().has(message.id)) {
        onEvent({ type: 'duplicate-ignored', id: message.id });
        return;
      }
      remember(message.id);
      onEvent(message);
    };

    socket.onclose = (event) => {
      onEvent({ type: 'client-closed', code: event.code });
      if (manuallyClosed) return;
      reconnectAttempts += 1;
      const delay = Math.min(500 * 2 ** (reconnectAttempts - 1), 5000);
      onEvent({ type: 'client-reconnecting', delay });
      reconnectTimer = setTimeout(open, delay);
    };
  }

  async function publish(text, type = 'browser-test') {
    const response = await fetchImpl(`${baseUrl}/notify`, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ target, text, type }),
    });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error || `HTTP ${response.status}`);
    return body;
  }

  function connect() {
    manuallyClosed = false;
    reconnectAttempts = 0;
    clearTimeout(reconnectTimer);
    if (socket) socket.close();
    open();
  }

  function close() {
    manuallyClosed = true;
    clearTimeout(reconnectTimer);
    if (socket) socket.close();
  }

  return { connect, close, publish, clearCursor };
}
