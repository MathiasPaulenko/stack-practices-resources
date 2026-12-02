import { createServer, IncomingMessage, ServerResponse } from 'http';
import { issueTicket, verifyToken } from './auth';

/**
 * Authenticated HTTP endpoint that issues single-use WebSocket tickets.
 * The client calls this right before opening the WebSocket connection,
 * so no long-lived credential ever travels in a URL.
 */
export const ticketServer = createServer(
  async (req: IncomingMessage, res: ServerResponse) => {
    if (req.method !== 'GET' || req.url !== '/api/ws-ticket') {
      res.writeHead(404).end();
      return;
    }

    const authHeader = req.headers.authorization;
    if (!authHeader?.startsWith('Bearer ')) {
      res.writeHead(401, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ error: 'authentication required' }));
      return;
    }

    try {
      const user = await verifyToken(authHeader.slice(7));
      const ticket = issueTicket(user.id, user.exp);
      res.writeHead(200, { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' });
      res.end(JSON.stringify({ ticket, ttl: 30 }));
    } catch {
      res.writeHead(401, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify({ error: 'invalid token' }));
    }
  },
);

if (require.main === module) {
  ticketServer.listen(8081, () => {
    console.log('Ticket endpoint on :8081 (GET /api/ws-ticket)');
  });
}
