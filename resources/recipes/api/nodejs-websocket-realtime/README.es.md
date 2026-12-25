# Laboratorio de reconexión y escalado con Socket.io

Complemento ejecutable de la receta de StackPractices [Socket.io en Node.js: reconexión, rooms y escalado](https://stackpractices.com/es/recipes/nodejs-websocket-realtime/).

El centro del proyecto es `server-core.mjs`: un servicio pequeño de rooms con validación de uniones y mensajes, acknowledgements, límite de ritmo por socket, recuperación de estado opcional y tres modos de adapter. `server.js` ejecuta ese servicio como demo local. `lab-server.js` expone algunos endpoints HTTP para que la suite black-box pueda forzar uniones remotas, emisiones desde el servidor y reintentos de acknowledgements.

## Ejecutar la demo local

Requiere Node.js 22 o superior.

```bash
npm ci
npm start
```

En otra terminal:

```bash
npm run client
```

Abre una tercera terminal y ejecuta `npm run client` otra vez si quieres un segundo miembro en la room. `ROOM`, `CLIENT`, `MESSAGE` y `SERVER_URL` se pueden definir como variables de entorno.

## Comprobar el artefacto copiado

```bash
npm run test:artifact
```

La comprobación del artefacto ejercita nombres de room inválidos, acknowledgements por room no unida y texto inválido, inclusión del emisor, límite de ritmo por socket, supresión de duplicados y restauración de `connectedAt` durante recovery en el `server-core.mjs` verbatim. Su receipt se escribe en `results/receipts/artifact-checks.txt`.

## Ejecutar el laboratorio medido

Requiere Docker Compose; renderizar los SVG también requiere Python 3. La suite es autocontenida, pero detiene y arranca los contenedores Redis y Node de este proyecto Compose mientras mide los fallos.

```bash
docker compose build
docker compose up -d
npm run lab
npm run render
```

Con los servicios Compose todavía activos, `node examples/streams-recovery-demo.mjs` ejecuta una recuperación Redis Streams entre nodos legible en terminal. Si tienes `vhs` y `ffmpeg` instalados, `npm run capture:recovery` graba el mismo script en `results/captures/socketio-streams-recovery.mp4` y `npm run capture:poster` extrae el frame del poster; el propio tape arranca los dos servicios Streams cuando hace falta.

Los resultados se escriben en `results/`:

- `behavior-matrix.json` — escenarios de reconexión, recovery, reinicio y caída de Redis en cuatro configuraciones.
- `join-race.json` — trials repetidos de join-then-emit remoto para Redis Pub/Sub y Redis Streams.
- `ack-retry.json` — conteos de invocaciones del handler y emisiones cuando se pierde el primer acknowledgement.
- `load-balancer.json` — comportamiento de polling y WebSocket con upstreams NGINX round-robin y sticky.
- `lb-sequence.json` — secuencias normalizadas de upstream NGINX que muestran por qué el polling round-robin pierde la sesión.
- `recovery-window.json` — tres trials de reconexión por adapter con periodos offline dentro y fuera de la ventana configurada.
- `reconnect-timeline.json` — una secuencia de recuperación con Redis Streams y sus tiempos.
- `receipts/` — salidas cortas en texto de las mismas mediciones.
- `assets/` — gráficos SVG generados por `lab/render_results.py`.
- `captures/` — grabación de terminal de la demo de recuperación Redis Streams entre nodos.

`results/run-manifest.json` registra la fecha de medición, la metodología y las versiones pinneadas. Cada corrida del laboratorio escribe un manifiesto nuevo; el renderer lo lee pero nunca lo reescribe.

## Topología Compose

| Servicio | Puerto local | Propósito |
|---|---:|---|
| `memory-off` | 19001 | un nodo, adapter en memoria, recovery desactivado |
| `memory-on` | 19002 | un nodo, adapter en memoria, recovery activado |
| `pubsub-a` / `pubsub-b` | 19011 / 19012 | dos nodos con el adapter Redis Pub/Sub |
| `streams-a` / `streams-b` | 19021 / 19022 | dos nodos con el adapter Redis Streams |
| `nginx-lb` | 19031 / 19032 | upstreams round-robin e `ip_hash` para los nodos Streams |

## Interruptores de ejecución

| Variable | Valor por defecto | Efecto |
|---|---|---|
| `ADAPTER` | `memory` | `memory`, `redis` o `streams` |
| `REDIS_URL` | `redis://localhost:6379` | Conexión Redis usada por los adapters en cluster |
| `RECOVERY` | `false` | Activa `connectionStateRecovery` cuando es true |
| `RECOVERY_MAX_MS` | `2000` | Ventana de retención de recovery en milisegundos |
| `CORS_ORIGIN` | `http://localhost:5173` | Orígenes de navegador permitidos, separados por comas |
| `MESSAGE_RATE_MAX` | `10` | Mensajes de room permitidos por socket en cada ventana |
| `MESSAGE_RATE_WINDOW_MS` | `1000` | Ventana del límite de ritmo en milisegundos |
| `DEDUPE_MESSAGES` | `true` | Demuestra el manejo idempotente de ids de mensaje reintentados |
| `DROP_FIRST_ACK` | `false` | Hook de laboratorio que descarta el primer acknowledgement de un id |

El almacén de deduplicación es pequeño y vive en memoria a propósito. Demuestra por qué los acknowledgements necesitan handlers idempotentes; no es un sistema durable de idempotencia.
