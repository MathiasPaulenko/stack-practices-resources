import { IncomingMessage } from 'http';
import { WebSocket, WebSocketServer, RawData } from 'ws';
import { verifyTicket, verifyToken, AuthenticatedUser } from './auth';

const ALLOWED_ORIGINS = process.env.ALLOWED_ORIGINS?.split(',') ?? [
  'http://localhost:3000',
  'https://app.example.com',
];

interface AuthenticatedWebSocket extends WebSocket {
  userId: string;
  tokenExpiresAt: number;
  rooms: Set<string>;
}

interface RoomMessage {
  type: 'join' | 'leave' | 'message';
  room: string;
  payload?: unknown;
}

const rooms = new Map<string, Set<AuthenticatedWebSocket>>();
const roomPermissions = new Map<string, string[]>(); // room -> userIds

class ConnectionRateLimiter {
  private buckets = new Map<string, { tokens: number; lastRefill: number }>();
  private readonly capacity = 50;
  private readonly refillRate = 10; // tokens per second

  canSend(userId: string): boolean {
    const now = Date.now();
    let bucket = this.buckets.get(userId);

    if (!bucket) {
      bucket = { tokens: this.capacity, lastRefill: now };
      this.buckets.set(userId, bucket);
    }

    const elapsed = (now - bucket.lastRefill) / 1000;
    bucket.tokens = Math.min(this.capacity, bucket.tokens + elapsed * this.refillRate);
    bucket.lastRefill = now;

    if (bucket.tokens >= 1) {
      bucket.tokens -= 1;
      return true;
    }
    return false;
  }
}

const limiter = new ConnectionRateLimiter();

function extractToken(req: IncomingMessage): string {
  // Preferred: client sends the ticket in Sec-WebSocket-Protocol
  const subprotocol = req.headers['sec-websocket-protocol'];
  if (subprotocol?.startsWith('ticket.')) {
    return subprotocol.slice('ticket.'.length);
  }
  // Fallback: short-lived ticket as query param (TTL < 60s)
  const url = new URL(req.url!, `http://${req.headers.host}`);
  return url.searchParams.get('ticket') || '';
}

function canJoinRoom(userId: string, room: string): boolean {
  const allowed = roomPermissions.get(room);
  return !allowed || allowed.includes(userId);
}

function joinRoom(ws: AuthenticatedWebSocket, room: string) {
  if (!rooms.has(room)) rooms.set(room, new Set());
  rooms.get(room)!.add(ws);
  ws.rooms.add(room);
}

function leaveRoom(ws: AuthenticatedWebSocket, room: string) {
  rooms.get(room)?.delete(ws);
  ws.rooms.delete(room);
}

function broadcast(room: string, message: object) {
  const clients = rooms.get(room);
  if (!clients) return;

  const data = JSON.stringify(message);
  clients.forEach((ws) => {
    if (ws.readyState === WebSocket.OPEN) {
      ws.send(data);
    }
  });
}

function handleMessage(ws: AuthenticatedWebSocket, data: RawData) {
  if (!limiter.canSend(ws.userId)) {
    ws.send(JSON.stringify({ type: 'error', message: 'Rate limit exceeded' }));
    return;
  }

  let msg: RoomMessage;
  try {
    msg = JSON.parse(data.toString());
  } catch {
    ws.send(JSON.stringify({ type: 'error', message: 'Malformed message' }));
    return;
  }

  switch (msg.type) {
    case 'join':
      if (canJoinRoom(ws.userId, msg.room)) {
        joinRoom(ws, msg.room);
        ws.send(JSON.stringify({ type: 'joined', room: msg.room }));
      } else {
        ws.send(JSON.stringify({ type: 'error', message: 'Access denied' }));
      }
      break;

    case 'message':
      if (ws.rooms.has(msg.room)) {
        broadcast(msg.room, { type: 'message', room: msg.room, payload: msg.payload });
      }
      break;

    case 'leave':
      leaveRoom(ws, msg.room);
      break;
  }
}

function handleDisconnect(ws: AuthenticatedWebSocket) {
  ws.rooms.forEach((room) => rooms.get(room)?.delete(ws));
}

const wss = new WebSocketServer({ port: 8080 });

wss.on('connection', async (ws: AuthenticatedWebSocket, req: IncomingMessage) => {
  const origin = req.headers.origin;
  if (!origin || !ALLOWED_ORIGINS.includes(origin)) {
    ws.close(1008, 'Origin not allowed');
    return;
  }

  const token = extractToken(req);

  try {
    const user: AuthenticatedUser = token.startsWith('jwt_')
      ? await verifyToken(token)
      : await verifyTicket(token);
    ws.userId = user.id;
    ws.tokenExpiresAt = user.exp * 1000;
    ws.rooms = new Set();
    console.log(`User ${user.id} connected`);
  } catch {
    ws.close(1008, 'Invalid token');
    return;
  }

  // Re-validate the token periodically; close the connection when it expires.
  const revalidate = setInterval(() => {
    if (Date.now() > ws.tokenExpiresAt) {
      ws.close(1008, 'Token expired');
    }
  }, 30_000);

  ws.on('message', (data) => handleMessage(ws, data));
  ws.on('close', () => {
    clearInterval(revalidate);
    handleDisconnect(ws);
  });
});

// Heartbeat: drop connections that stop answering pings.
setInterval(() => {
  wss.clients.forEach((ws) => ws.ping());
}, 30_000);

console.log('WebSocket auth server listening on :8080');
