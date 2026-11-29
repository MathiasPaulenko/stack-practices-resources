/**
 * Browser-side client: fetches a single-use ticket over authenticated HTTP
 * and opens the WebSocket with the ticket in Sec-WebSocket-Protocol.
 * Nothing long-lived ever touches a URL.
 */
export async function connectWebSocket(
  wsUrl: string,
  onMessage: (data: unknown) => void,
): Promise<WebSocket> {
  const { ticket } = await fetch('/api/ws-ticket', {
    credentials: 'include',
  }).then((r) => {
    if (!r.ok) throw new Error('ticket request failed');
    return r.json();
  });

  const ws = new WebSocket(wsUrl, [`ticket.${ticket}`]);

  ws.onmessage = (event) => onMessage(JSON.parse(event.data));
  ws.onclose = (event) => {
    // 1008 = policy violation (auth/origin). Do not retry in a loop.
    if (event.code !== 1008) {
      setTimeout(() => connectWebSocket(wsUrl, onMessage), backoff());
    }
  };

  return ws;
}

let attempts = 0;
function backoff(): number {
  return Math.min(1000 * 2 ** attempts++, 30_000);
}
