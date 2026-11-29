# WebSocket Authentication — Companion Resources

Companion project for the [WebSocket authentication recipe](https://stackpractices.com/recipes/websocket-authentication/) on StackPractices — a runnable `ws` server with ticket-based handshake auth, origin validation, room authorization, per-connection rate limiting, and token re-validation.

## Contents

- `server.ts` — `ws` server: origin allowlist, ticket/JWT validation on handshake, room permissions, token-bucket rate limiter, periodic token re-validation, and ping heartbeat.
- `auth.ts` — single-use ticket store (in-memory; swap for Redis in multi-instance setups) plus a placeholder `verifyToken` to wire your real JWT check.
- `ticket-endpoint.ts` — authenticated HTTP endpoint (`GET /api/ws-ticket`) that issues 30-second single-use tickets.
- `client.ts` — browser client that fetches a ticket and connects with `Sec-WebSocket-Protocol`, with exponential-backoff reconnection that stops on close code 1008.
- `package.json` — dependencies and start scripts.

## Usage

```bash
npm install
npm run start:tickets  # ticket endpoint on :8081
npm start              # ws server on :8080
```

Then call `connectWebSocket('wss://your-host/realtime', onMessage)` from your app. The client fetches `/api/ws-ticket` first and passes the ticket via subprotocol header, so nothing long-lived ends up in a URL or an access log.

`verifyToken` in `auth.ts` is a placeholder — replace it with your real JWT verification (`jsonwebtoken`, `jose`, ...). `roomPermissions` is in-memory too; load it from your authorization source.
