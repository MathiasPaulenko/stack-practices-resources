import { IncomingMessage } from 'http';
import { WebSocket, WebSocketServer, RawData } from 'ws';
import { verifyTicket, AuthenticatedUser } from './auth';

const DEFAULT_ALLOWED_ORIGINS = process.env.ALLOWED_ORIGINS
  ?.split(',')
  .map((origin) => origin.trim())
  .filter(Boolean) ?? [
  'http://localhost:3000',
  'https://app.example.com',
];

interface AuthenticatedRequest extends IncomingMessage {
  authenticatedUser?: AuthenticatedUser;
}

interface AuthenticatedWebSocket extends WebSocket {
  userId: string;
  tokenExpiresAt: number;
  rooms: Set<string>;
  isAlive: boolean;
}

interface RoomMessage {
  type: 'join' | 'leave' | 'message';
  room: string;
  payload?: unknown;
}

export interface WebSocketAuthServerOptions {
  port?: number;
  allowedOrigins?: string[];
  heartbeatIntervalMs?: number;
}

export interface WebSocketAuthServer {
  wss: WebSocketServer;
  close: () => Promise<void>;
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
const MAX_MESSAGE_BYTES = 16 * 1024;

function extractTicket(req: IncomingMessage): string {
  const subprotocols = req.headers['sec-websocket-protocol']
    ?.split(',')
    .map((protocol) => protocol.trim()) ?? [];
  const ticketProtocol = subprotocols.find((protocol) => protocol.startsWith('ticket.'));
  if (ticketProtocol) {
    return ticketProtocol.slice('ticket.'.length);
  }

  // Fallback: short-lived ticket as query param (TTL < 60s). Query strings end
  // up in access logs, so long-lived JWTs are never accepted here.
  const url = new URL(req.url ?? '/', `http://${req.headers.host ?? 'localhost'}`);
  return url.searchParams.get('ticket') || '';
}

async function authenticateRequest(req: IncomingMessage): Promise<AuthenticatedUser> {
  const ticket = extractTicket(req);
  if (!ticket) throw new Error('missing ticket');
  return verifyTicket(ticket);
}

function selectSubprotocol(protocols: Set<string>): string | false {
  for (const protocol of protocols) {
    if (protocol.startsWith('ticket.')) return protocol;
  }
  return false;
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
  const clients = rooms.get(room);
  clients?.delete(ws);
  if (clients?.size === 0) rooms.delete(room);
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

function parseRoomMessage(data: RawData): RoomMessage | null {
  let parsed: unknown;
  try {
    parsed = JSON.parse(data.toString());
  } catch {
    return null;
  }

  if (typeof parsed !== 'object' || parsed === null) return null;
  const candidate = parsed as { type?: unknown; room?: unknown; payload?: unknown };
  const type = candidate.type;
  if (type !== 'join' && type !== 'leave' && type !== 'message') return null;
  if (typeof candidate.room !== 'string' || candidate.room.length === 0) return null;

  return { type, room: candidate.room, payload: candidate.payload };
}

function handleMessage(ws: AuthenticatedWebSocket, data: RawData) {
  if (!limiter.canSend(ws.userId)) {
    ws.send(JSON.stringify({ type: 'error', message: 'Rate limit exceeded' }));
    return;
  }

  const msg = parseRoomMessage(data);
  if (!msg) {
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
  [...ws.rooms].forEach((room) => leaveRoom(ws, room));
}

export function createWebSocketAuthServer(
  options: WebSocketAuthServerOptions = {},
): WebSocketAuthServer {
  const allowedOrigins = options.allowedOrigins ?? DEFAULT_ALLOWED_ORIGINS;
  const heartbeatIntervalMs = options.heartbeatIntervalMs ?? 30_000;

  const wss = new WebSocketServer({
    port: options.port ?? 8080,
    maxPayload: MAX_MESSAGE_BYTES,
    handleProtocols: selectSubprotocol,
    verifyClient: (info, callback) => {
      const origin = info.origin || info.req.headers.origin;
      if (!origin || !allowedOrigins.includes(origin)) {
        callback(false, 403, 'Origin not allowed');
        return;
      }

      authenticateRequest(info.req)
        .then((user) => {
          (info.req as AuthenticatedRequest).authenticatedUser = user;
          callback(true);
        })
        .catch(() => {
          callback(false, 401, 'Invalid token');
        });
    },
  });

  wss.on('connection', (socket: WebSocket, req: IncomingMessage) => {
    const ws = socket as AuthenticatedWebSocket;
    const user = (req as AuthenticatedRequest).authenticatedUser;

    if (!user) {
      ws.close(1008, 'Invalid token');
      return;
    }

    ws.userId = user.id;
    ws.tokenExpiresAt = user.exp * 1000;
    ws.rooms = new Set();
    ws.isAlive = true;
    ws.on('pong', () => {
      ws.isAlive = true;
    });
    // Client frame errors are normal input validation failures; ws closes the
    // socket itself, and this listener keeps them from crashing the process.
    ws.on('error', () => {});
    console.log(`User ${user.id} connected`);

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

  // Heartbeat: terminate connections that miss a full ping/pong cycle.
  const heartbeat = setInterval(() => {
    wss.clients.forEach((socket) => {
      const ws = socket as AuthenticatedWebSocket;
      if (!ws.isAlive) {
        ws.terminate();
        return;
      }
      ws.isAlive = false;
      ws.ping();
    });
  }, heartbeatIntervalMs);

  return {
    wss,
    close: () => new Promise<void>((resolve, reject) => {
      clearInterval(heartbeat);
      wss.clients.forEach((client) => client.terminate());
      wss.close((error) => {
        if (error) reject(error);
        else resolve();
      });
    }),
  };
}

if (require.main === module) {
  createWebSocketAuthServer();
  console.log('WebSocket auth server listening on :8080');
}
