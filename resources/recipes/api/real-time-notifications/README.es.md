# Notificaciones en tiempo real: laboratorio de entrega multi-instancia

Companion ejecutable de la receta [real-time notifications](https://stackpractices.com/es/recipes/real-time-notifications/) de StackPractices.

No son tres demos de WebSocket sin relación. Los servidores Node.js, FastAPI y Spring Boot implementan el mismo contrato de entrega: persistir antes, empujar por Redis pub/sub, mantener un Redis Stream acotado por target, reenviar desde un cursor de cliente y devolver un gap explícito cuando ese cursor expiró.

## Estructura

| Ruta | Propósito |
|------|-----------|
| `contract.js` | Núcleo JavaScript de replay/entrega local copiado verbatim en la receta |
| `contract.py` | Núcleo Python de replay/entrega local copiado verbatim en la receta |
| `src/main/java/com/stackpractices/notifications/NotificationContract.java` | Núcleo Java de replay/entrega local copiado verbatim en la receta |
| `server.js` | Servidor de laboratorio Node.js construido sobre `contract.js` |
| `server.py` | Servidor de laboratorio FastAPI construido sobre `contract.py` |
| `src/main/java/com/stackpractices/notifications/NotificationServer.java` | Servidor de laboratorio Spring Boot construido sobre `NotificationContract.java` |
| `client.html` / `client-core.mjs` | Cliente de navegador con persistencia de cursor y deduplicación |
| `publish.js` | Publicador manual que usa la ruta de escritura HTTP en vez de saltársela |
| `lab/run.js` | Escenarios black-box de fan-out, replay, retención, autorización y failover |
| `lab/test-client-core.mjs` | Prueba con WebSocket simulado para persistencia de cursor, dedupe, reconexión y publicación |
| `lab/browser-check.cjs` | Prueba en Chrome real la persistencia del cursor al cerrar la página y reconectar; `--video` graba la misma corrida |
| `lab/measure-retention.cjs` | Mide memoria Redis de streams acotados por target en varios tamaños de retención |
| `lab/render_results.py` | Genera los SVG de evidencia desde el JSON medido |
| `results/` | Datasets medidos, gráficos generados y captura del replay en navegador |
| `docker-compose.yml` | Redis más dos instancias independientes de cada backend |

## Ejecutar todo el laboratorio

Necesitas Docker con Compose, Node.js para el harness local y el publicador, Python para el renderer de SVG y Chrome para la prueba de navegador. FFmpeg solo hace falta para grabar la captura del navegador. Los servidores de aplicación corren en contenedores, así que no requieren Python, Node.js ni Java instalados localmente.

```bash
docker compose build
docker compose up -d redis node-a node-b python-a python-b java-a java-b
npm ci
node lab/test-client-core.mjs
npm run capture:browser
node lab/measure-retention.cjs
node lab/run.js --backend=all
python lab/render_results.py
```

Usa `node lab/browser-check.cjs` en vez de `npm run capture:browser` cuando solo necesites la aserción y no el vídeo.

`/health` comprueba Redis en vez de limitarse a informar que el proceso web está vivo.

El runner escribe `results/delivery-matrix.json` y `results/reconnect-timeline.json`; la prueba de navegador escribe `results/browser-replay.json`; la medición de retención escribe `results/retention-memory.json` y `results/retention-scaling.json`; el renderer escribe los SVG. La corrida del 15 de diciembre de 2026 pasó 27/27 checks black-box: 9 escenarios en cada uno de los 3 runtimes.

Para iterar con un solo backend:

```bash
node lab/run.js --backend=node
node lab/run.js --backend=python
node lab/run.js --backend=java
```

Al terminar:

```bash
docker compose down
```

## Probarlo manualmente

Abre una de estas URLs y usa los botones para conectar y publicar:

- Node A: <http://127.0.0.1:18101/>
- Node B: <http://127.0.0.1:18102/>
- Python A: <http://127.0.0.1:18111/>
- Python B: <http://127.0.0.1:18112/>
- Java A: <http://127.0.0.1:18121/>
- Java B: <http://127.0.0.1:18122/>

También puedes publicar por la API de escritura:

```bash
node publish.js room:orders "pedido 123 enviado"
PORT=18112 node publish.js room:orders "publicado desde python-b"
```

El cliente del navegador guarda el último id de notificación en `localStorage` y lo envía como `lastSeen` al reconectar. Abre el mismo target en A, cierra la página, publica desde B y vuelve a abrir la página en A: el stream compartido permite que A reenvíe una escritura aceptada por B. No esperes que el cursor se mueva al abrir directamente el puerto de B; puertos localhost distintos son orígenes distintos para el navegador. El failover de navegador entre instancias corresponde a un origen público único o balanceador, mientras `lab/run.js` demuestra la portabilidad del cursor a nivel de red pasando `lastSeen` por sí mismo.

## Qué demuestran los checks

`delivery-matrix.json` compara comportamiento en vivo, no similitud de código fuente:

- un mensaje de room publicado por una instancia llega a sockets conectados a la otra;
- los mensajes `user:<id>` llegan a todas las conexiones de ese usuario y no a sockets ajenos en la misma instancia;
- un mensaje `ephemeral:*` publicado mientras el cliente está desconectado se pierde, lo que demuestra la base at-most-once de pub/sub;
- un target durable `room:*` reenvía solo entradas posteriores a `lastSeen` cuando el cliente vuelve;
- el mismo cursor funciona aunque la reconexión caiga en la instancia hermana;
- el solapamiento de replay es seguro porque el cliente deduplica ids estables;
- cuando la retención exacta de `MAXLEN` recorta el cursor, el servidor devuelve `cursor-expired` en vez de saltarse historia en silencio;
- una conexión al target `user:*` de otra persona se cierra con código 4403;
- parar una instancia de aplicación no destruye el estado durable de replay, porque el stream vive en Redis.

## Resumen del protocolo

Publica por cualquier instancia:

```bash
curl -X POST http://127.0.0.1:18101/notify \
  -H 'content-type: application/json' \
  -d '{"target":"room:orders","text":"pedido enviado","type":"info"}'
```

Conecta un cliente:

```text
ws://127.0.0.1:18102/ws?target=room:orders&user=alice&lastSeen=1797295158822-0
```

El servidor primero envía un mensaje de control `connected`. Las notificaciones durables tienen esta forma:

```json
{"type":"notification","id":"1797295158851-0","target":"room:orders","kind":"info","text":"pedido enviado","ts":1797295158851,"instance":"node-a"}
```

Si el cursor es inválido o expiró, el servidor envía:

```json
{"type":"gap","reason":"cursor-expired","target":"room:orders"}
```

## Frontera operativa

El laboratorio es pequeño a propósito. Demuestra semántica de entrega entre instancias; no implementa verificación JWT de producción, políticas de autorización por usuario, consumer groups, cifrado extremo a extremo ni una inbox durable de notificaciones. El parámetro `user` es un hook de identidad para probar el comportamiento multi-instancia sin ocultar el contrato de entrega detrás de una integración de auth. Sustitúyelo por autenticación real antes de usar esta topología en producción.
