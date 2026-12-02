/**
 * Browser-side client: fetches a single-use ticket over authenticated HTTP
 * and opens the WebSocket with the ticket in Sec-WebSocket-Protocol.
 * Nothing long-lived ever touches a URL.
 */
interface ReconnectState {
  attempts: number;
}

class TicketRequestError extends Error {
  constructor(public readonly status: number) {
    super('ticket request failed');
  }
}

export async function connectWebSocket(
  wsUrl: string,
  accessToken: string,
  onMessage: (data: unknown) => void,
): Promise<WebSocket> {
  const state: ReconnectState = { attempts: 0 };
  const ticket = await requestTicket(accessToken);
  return openWebSocket(wsUrl, accessToken, onMessage, state, ticket);
}

async function requestTicket(accessToken: string): Promise<string> {
  // The ticket endpoint only issues a single-use ticket to a caller that
  // presents the access token, so no long-lived credential enters the WS URL.
  const response = await fetch('/api/ws-ticket', {
    headers: {
      Authorization: `Bearer ${accessToken}`,
    },
  });
  if (!response.ok) throw new TicketRequestError(response.status);

  const body = (await response.json()) as { ticket: string };
  return body.ticket;
}

function openWebSocket(
  wsUrl: string,
  accessToken: string,
  onMessage: (data: unknown) => void,
  state: ReconnectState,
  ticket: string,
): WebSocket {
  const ws = new WebSocket(wsUrl, [`ticket.${ticket}`]);

  ws.onopen = () => {
    state.attempts = 0;
  };
  ws.onmessage = (event) => onMessage(JSON.parse(event.data));
  ws.onclose = (event) => {
    // 1000 is an intentional close; 1008 is a policy violation (auth/origin).
    if (event.code !== 1000 && event.code !== 1008) {
      scheduleReconnect(wsUrl, accessToken, onMessage, state);
    }
  };

  return ws;
}

function scheduleReconnect(
  wsUrl: string,
  accessToken: string,
  onMessage: (data: unknown) => void,
  state: ReconnectState,
) {
  const delay = backoff(state.attempts);
  state.attempts += 1;

  setTimeout(() => {
    void reconnect(wsUrl, accessToken, onMessage, state);
  }, delay);
}

async function reconnect(
  wsUrl: string,
  accessToken: string,
  onMessage: (data: unknown) => void,
  state: ReconnectState,
) {
  try {
    const ticket = await requestTicket(accessToken);
    openWebSocket(wsUrl, accessToken, onMessage, state, ticket);
  } catch (error) {
    if (
      error instanceof TicketRequestError
      && (error.status === 401 || error.status === 403)
    ) {
      return;
    }
    scheduleReconnect(wsUrl, accessToken, onMessage, state);
  }
}

function backoff(attempts: number): number {
  return Math.min(1000 * 2 ** attempts, 30_000);
}
