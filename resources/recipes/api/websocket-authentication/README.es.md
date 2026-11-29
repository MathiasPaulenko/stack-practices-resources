# Autenticación WebSocket — Recursos del companion

Proyecto companion de la [receta de autenticación WebSocket](https://stackpractices.com/es/recipes/websocket-authentication/) en StackPractices — un servidor `ws` ejecutable con autenticación por ticket en el handshake, validación de origen, autorización por salas, rate limiting por conexión y revalidación de tokens.

## Contenido

- `server.ts` — servidor `ws`: lista de orígenes permitidos, validación de ticket/JWT en el handshake, permisos de salas, rate limiter token-bucket, revalidación periódica del token y heartbeat con ping.
- `auth.ts` — almacén de tickets de un solo uso (en memoria; usa Redis en despliegues multi-instancia) más un `verifyToken` de placeholder para conectar tu verificación JWT real.
- `ticket-endpoint.ts` — endpoint HTTP autenticado (`GET /api/ws-ticket`) que emite tickets de un solo uso de 30 segundos.
- `client.ts` — cliente de navegador que pide un ticket y conecta con `Sec-WebSocket-Protocol`, con reconexión de backoff exponencial que se detiene ante close code 1008.
- `package.json` — dependencias y scripts de arranque.

## Uso

```bash
npm install
npm run start:tickets  # endpoint de tickets en :8081
npm start              # servidor ws en :8080
```

Después llama a `connectWebSocket('wss://tu-host/realtime', onMessage)` desde tu app. El cliente pide `/api/ws-ticket` primero y pasa el ticket por el header de subprotocolo, así nada de larga duración termina en una URL ni en un access log.

`verifyToken` en `auth.ts` es un placeholder — reemplázalo por tu verificación JWT real (`jsonwebtoken`, `jose`, ...). `roomPermissions` también está en memoria; cárgalo desde tu fuente de autorización.
