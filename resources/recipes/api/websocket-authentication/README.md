# WebSocket Authentication — Companion Resources

Companion project for the [WebSocket authentication recipe](https://stackpractices.com/recipes/websocket-authentication/) on StackPractices — a runnable `ws` server with pre-upgrade ticket authentication, origin validation, room authorization, per-user rate limiting, and token re-validation.

## Contents

- `server.ts` — `ws` server: `verifyClient` handshake validation for origin and single-use tickets, subprotocol negotiation, room permissions, token-bucket rate limiting, periodic token re-validation, a 16 KiB payload cap, malformed-message validation, and a ping/pong heartbeat that terminates silent sockets.
- `auth.ts` — single-use ticket store with expiry cleanup (in-memory; swap for Redis in multi-instance setups) plus a placeholder `verifyToken` to wire your real JWT check.
- `ticket-endpoint.ts` — bearer-authenticated HTTP endpoint (`GET /api/ws-ticket`) that issues 30-second single-use tickets with `Cache-Control: no-store`.
- `client.ts` — browser client that sends the access token as `Authorization: Bearer ...`, fetches a ticket, and connects with `Sec-WebSocket-Protocol`; reconnection uses exponential backoff and stops after an intentional close, on close code 1008, or when the ticket endpoint rejects the access token.
- `server.test.ts`, `client.test.ts`, `ticket-endpoint.test.ts` — `node:test` coverage for pre-upgrade rejection, ticket replay and expiry, valid-ticket handshakes, malformed and oversized messages, rate limiting, heartbeat termination, reconnect behavior, and the bearer-ticket flow.
- `package.json`, `tsconfig.json` — dependencies, scripts, and strict TypeScript configuration.

## Usage

```bash
npm install
npm run start:tickets  # ticket endpoint on :8081
npm start              # ws server on :8080
npm test               # node:test suite
npm run typecheck      # strict TypeScript check
```

Then call `connectWebSocket('wss://your-host/realtime', accessToken, onMessage)` from your app. The browser helper uses the relative `/api/ws-ticket` path, so in local development proxy that path from your app origin to the ticket endpoint on `:8081`. The client presents the access token to `/api/ws-ticket` and passes only the resulting single-use ticket to the WebSocket handshake, so nothing long-lived ends up in a URL or an access log. The ticket TTL only bounds how long the client has to spend the ticket; post-connect re-validation uses the access token expiry carried when the ticket was issued.

`verifyToken` in `auth.ts` is a placeholder — replace it with your real JWT verification (`jsonwebtoken`, `jose`, ...). `roomPermissions` is in-memory too; load it from your authorization source.
