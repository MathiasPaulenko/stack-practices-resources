import { createHash, randomBytes } from 'crypto';

export interface AuthenticatedUser {
  id: string;
  exp: number; // unix seconds
}

interface Ticket {
  userId: string;
  exp: number; // unix seconds
  used: boolean;
}

// In-memory single-use ticket store. In production use Redis with SETEX
// so tickets work across instances and expire on their own.
const tickets = new Map<string, Ticket>();

const TICKET_TTL_SECONDS = 30;

/**
 * Issues a single-use ticket for an authenticated user.
 * Call this from the authenticated HTTP endpoint (see ticket-endpoint.ts).
 */
export function issueTicket(userId: string): string {
  const ticket = `rnd_${randomBytes(24).toString('hex')}`;
  tickets.set(ticket, {
    userId,
    exp: Math.floor(Date.now() / 1000) + TICKET_TTL_SECONDS,
    used: false,
  });
  return ticket;
}

/**
 * Validates and consumes a single-use ticket.
 * Throws if the ticket is unknown, expired, or already consumed.
 */
export async function verifyTicket(ticket: string): Promise<AuthenticatedUser> {
  const entry = tickets.get(ticket);
  if (!entry || entry.used) throw new Error('invalid ticket');
  if (entry.exp * 1000 < Date.now()) throw new Error('ticket expired');
  entry.used = true;
  return { id: entry.userId, exp: entry.exp };
}

/**
 * Placeholder JWT verification. Wire to your real auth (jsonwebtoken, jose, ...).
 * Token shape expected by server.ts: "jwt_<payload>" — replace with real JWT.
 */
export async function verifyToken(token: string): Promise<AuthenticatedUser> {
  if (!token.startsWith('jwt_')) throw new Error('invalid token');
  const id = createHash('sha256').update(token).digest('hex').slice(0, 12);
  return { id, exp: Math.floor(Date.now() / 1000) + 3600 };
}
