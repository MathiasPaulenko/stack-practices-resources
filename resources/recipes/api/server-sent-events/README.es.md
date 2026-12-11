# Server-Sent Events — Laboratorio de contrato

Companion ejecutable de la receta [Server-Sent Events](https://stackpractices.com/es/recipes/server-sent-events/) en StackPractices.

Esto es un laboratorio black-box del contrato, no tres demos independientes. Las implementaciones en Flask, Express y `HttpServer` del JDK emiten los mismos bytes SSE canónicos. El runner de conformidad compara lo que llega por HTTP y el script de Playwright mide lo que un `EventSource` real de Chromium hace con esos bytes.

## Estructura

| Ruta | Propósito |
|------|-----------|
| `canonical.py` | Núcleo Flask autocontenido de `/canonical`, copiado verbatim en la receta |
| `canonical.js` | Núcleo Express autocontenido de `/canonical`, copiado verbatim en la receta |
| `CanonicalServer.java` | Núcleo Java 21 autocontenido de `/canonical`, copiado verbatim en la receta |
| `server.py` | Servidor Flask del laboratorio: importa `canonical.py` y añade `/edge`, `/replay` y endpoints de medición |
| `server.js` | Servidor Express del laboratorio construido sobre `canonical.js` |
| `Server.java` | Servidor Java del laboratorio construido sobre `CanonicalServer.java` |
| `client.html` | Demo de navegador conectada a `/replay` |
| `lab/run_conformance.py` | Comprobaciones black-box de bytes exactos, headers, entrega incremental y replay |
| `lab/measure_flush_distribution.py` | Repite la petición canónica y registra la llegada de cada chunk |
| `lab/capture_browser_events.py` | Medición en Chromium de parsing, reconexión y casos borde |
| `lab/render_results.py` | Genera los SVG de evidencia desde los JSON medidos |
| `results/` | Datasets medidos y gráficos generados |
| `nginx.conf` | Referencia mínima de proxy; la matriz medida de producción está en el companion de Go |

## Ejecutar todo con Docker

Requiere Docker con Compose. No hace falta instalar Python, Node.js ni Java para los servidores.

```bash
docker compose build
docker compose up -d python-server node-server java-server
docker compose --profile measure run --rm conformance-runner
docker compose --profile measure run --rm flush-distribution-runner
```

Los runners escriben `results/conformance-matrix.json` y `results/flush-distribution.json`. La corrida de conformidad del 11 de diciembre de 2026 pasó 6/6 comprobaciones en los tres backends; la corrida repetida de flush pasó 10/10 peticiones por backend.

## Medir un navegador real

La prueba de navegador usa el servidor Node publicado en el puerto 18081. El comportamiento de `EventSource` pertenece al navegador, así que alcanza con un backend conforme; la parte que debe ser idéntica entre backends es la matriz cruda del contrato.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-capture.txt
python -m playwright install chromium
python lab/capture_browser_events.py --base http://127.0.0.1:18081 --out results/browser-events.json
```

Después regenera los gráficos SVG:

```bash
python lab/render_results.py
```

Detén el laboratorio al terminar:

```bash
docker compose down
```

## Ejecutar un servidor local

Python:

```bash
pip install flask==3.1.2
python server.py
```

Node.js:

```bash
npm ci
npm start
```

Java 21+:

```bash
javac CanonicalServer.java Server.java
java Server
```

Cada servidor escucha en el puerto 8000. Endpoints útiles:

```bash
curl -N http://localhost:8000/canonical
curl -N http://localhost:8000/edge
curl -N http://localhost:8000/replay
```

Abre `http://localhost:8000/` para la demo de navegador. El servidor cierra deliberadamente la primera respuesta de `/replay` después del evento 2. Chromium reconecta con `Last-Event-ID: 2`; el servidor responde con los eventos 3 y 4. `/debug/replay-requests` existe solo para que el laboratorio pueda probar qué header recibió el servidor.

## Qué demuestran las comprobaciones

`conformance-matrix.json` compara comportamiento HTTP en vivo, no texto fuente:

- la respuesta es `text/event-stream` y la aplicación no impone `Connection: keep-alive`;
- `/canonical` produce bytes idénticos en los tres runtimes;
- el primer frame canónico llega cientos de milisegundos antes que el frame final retrasado, así que los writes realmente se envían;
- `flush-distribution.json` repite esa medición 10 veces por backend en lugar de depender de una sola petición afortunada;
- `/edge` preserva campos desconocidos, un `retry` inválido, un ID con NUL y un frame final incompleto exactamente como bytes en el wire;
- `/replay` cierra después de los eventos 1–2 en la primera petición y emite solo los eventos 3–4 cuando el cliente envía `Last-Event-ID: 2`.

`browser-events.json` registra lo que Chromium hizo con ese contrato: `data` multilínea unido con `\n`, eventos nombrados despachados por tipo, comentarios ignorados, campos de control inválidos tratados según la especificación HTML y una reconexión medida de 252,7 ms después de `retry: 250` en la corrida del 11 de diciembre de 2026.
