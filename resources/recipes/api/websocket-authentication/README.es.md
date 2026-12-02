# Autenticación WebSocket — Recursos del companion

Proyecto companion de la [receta de autenticación WebSocket](https://stackpractices.com/es/recipes/websocket-authentication/) en StackPractices — un servidor `ws` ejecutable con autenticación por ticket antes del upgrade, validación de origen, autorización por salas, rate limiting por usuario y revalidación de tokens.

## Contenido

- `server.ts` — servidor `ws`: validación en el handshake con `verifyClient` para origen y tickets de un solo uso, negociación de subprotocolo, permisos de salas, rate limiting token-bucket, revalidación periódica del token, límite de payload de 16 KiB, validación de mensajes malformados y heartbeat ping/pong que termina sockets que no responden.
- `auth.ts` — almacén de tickets de un solo uso con limpieza de expirados (en memoria; usa Redis en despliegues multi-instancia) más un `verifyToken` de placeholder para conectar tu verificación JWT real.
- `ticket-endpoint.ts` — endpoint HTTP autenticado con Bearer (`GET /api/ws-ticket`) que emite tickets de un solo uso de 30 segundos con `Cache-Control: no-store`.
- `client.ts` — cliente de navegador que envía el access token como `Authorization: Bearer ...`, pide un ticket y conecta con `Sec-WebSocket-Protocol`; la reconexión usa backoff exponencial y se detiene tras un cierre intencional, ante close code 1008 o si el endpoint de tickets rechaza el access token.
- `server.test.ts`, `client.test.ts`, `ticket-endpoint.test.ts` — cobertura con `node:test` para rechazo antes del upgrade, replay y expiración de tickets, handshakes válidos, mensajes malformados y oversized, rate limiting, terminate por heartbeat, reconexión y flujo Bearer → ticket.
- `package.json`, `tsconfig.json` — dependencias, scripts y configuración estricta de TypeScript.

## Uso

```bash
npm install
npm run start:tickets  # endpoint de tickets en :8081
npm start              # servidor ws en :8080
npm test               # suite node:test
npm run typecheck      # chequeo estricto de TypeScript
```

Después llama a `connectWebSocket('wss://tu-host/realtime', accessToken, onMessage)` desde tu app. El cliente usa la ruta relativa `/api/ws-ticket`, así que en desarrollo local proxifica esa ruta desde el origen de tu app hacia el endpoint de tickets en `:8081`. El cliente presenta el access token a `/api/ws-ticket` y solo pasa el ticket de un solo uso al handshake WebSocket, así nada de larga duración termina en una URL ni en un access log. El TTL del ticket solo limita cuánto tiempo tiene el cliente para usarlo; la revalidación posterior usa la expiración del access token guardada al emitir el ticket.

`verifyToken` en `auth.ts` es un placeholder — reemplázalo por tu verificación JWT real (`jsonwebtoken`, `jose`, ...). `roomPermissions` también está en memoria; cárgalo desde tu fuente de autorización.
