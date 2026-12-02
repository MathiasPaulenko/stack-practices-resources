import { createHash, randomBytes } from 'crypto';

export interface AuthenticatedUser {
  id: string;
  exp: number; // unix seconds
}

interface Ticket {
  userId: string;
  ticketExpiresAt: number; // unix seconds
  tokenExpiresAt: number; // unix seconds
}

// In-memory single-use ticket store. In production use Redis with SETEX
// so tickets work across instances and expiry is shared.
const tickets = new Map<string, Ticket>();

const TICKET_TTL_SECONDS = 30;
const ticketCleanup = setInterval(pruneExpiredTickets, TICKET_TTL_SECONDS * 1000);
ticketCleanup.unref();

/**
 * Issues a single-use ticket for an authenticated user.
 * Call this from the authenticated HTTP endpoint (see ticket-endpoint.ts).
 */
export function issueTicket(userId: string, tokenExpiresAt: number): string {
  const ticket = `rnd_${randomBytes(24).toString('hex')}`;
  tickets.set(ticket, {
    userId,
    ticketExpiresAt: Math.floor(Date.now() / 1000) + TICKET_TTL_SECONDS,
    tokenExpiresAt,
  });
  return ticket;
}

/**
 * Validates and consumes a single-use ticket.
 * Throws if the ticket is unknown, expired, already consumed, or tied to an expired token.
 */
export async function verifyTicket(ticket: string): Promise<AuthenticatedUser> {
  const entry = tickets.get(ticket);
  if (!entry) throw new Error('invalid ticket');

  const now = Date.now();
  if (entry.ticketExpiresAt * 1000 < now) {
    tickets.delete(ticket);
    throw new Error('ticket expired');
  }
  if (entry.tokenExpiresAt * 1000 < now) {
    tickets.delete(ticket);
    throw new Error('token expired');
  }

  tickets.delete(ticket);
  return { id: entry.userId, exp: entry.tokenExpiresAt };
}

function pruneExpiredTickets() {
  const now = Date.now();
  tickets.forEach((entry, ticket) => {
    if (entry.ticketExpiresAt * 1000 < now || entry.tokenExpiresAt * 1000 < now) {
      tickets.delete(ticket);
    }
  });
}

/**
 * Placeholder JWT verification. Wire to your real auth (jsonwebtoken, jose, ...).
 * Token shape expected by ticket-endpoint.ts: "jwt_<payload>" — replace with real JWT.
 */
export async function verifyToken(token: string): Promise<AuthenticatedUser> {
  if (!token.startsWith('jwt_')) throw new Error('invalid token');
  const id = createHash('sha256').update(token).digest('hex').slice(0, 12);
  return { id, exp: Math.floor(Date.now() / 1000) + 3600 };
}
