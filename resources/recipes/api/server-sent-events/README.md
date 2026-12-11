# Server-Sent Events — Contract Lab

Runnable companion for the [Server-Sent Events](https://stackpractices.com/recipes/server-sent-events/) recipe on StackPractices.

This is a black-box contract lab, not three unrelated demos. The Flask, Express, and JDK `HttpServer` implementations emit the same canonical SSE bytes. The conformance runner compares what arrives over HTTP, and the Playwright script measures what a real Chromium `EventSource` does with those bytes.

## Layout

| Path | Purpose |
|------|---------|
| `canonical.py` | Self-contained Flask `/canonical` core copied verbatim into the recipe |
| `canonical.js` | Self-contained Express `/canonical` core copied verbatim into the recipe |
| `CanonicalServer.java` | Self-contained Java 21 `/canonical` core copied verbatim into the recipe |
| `server.py` | Flask lab server: imports `canonical.py` and adds `/edge`, `/replay`, and measurement endpoints |
| `server.js` | Express lab server built on `canonical.js` |
| `Server.java` | Java lab server built on `CanonicalServer.java` |
| `client.html` | Browser demo connected to `/replay` |
| `lab/run_conformance.py` | Black-box checks for exact bytes, headers, incremental delivery, and replay |
| `lab/measure_flush_distribution.py` | Repeats the canonical request and records every chunk arrival time |
| `lab/capture_browser_events.py` | Chromium measurement of parsing, reconnection, and edge cases |
| `lab/render_results.py` | Generates the SVG evidence charts from the measured JSON |
| `results/` | Measured datasets and generated charts |
| `nginx.conf` | Minimal proxy reference; the measured production proxy matrix lives in the Go companion |

## Run everything with Docker

Requires Docker with Compose. No local Python, Node.js, or Java installation is needed for the servers.

```bash
docker compose build
docker compose up -d python-server node-server java-server
docker compose --profile measure run --rm conformance-runner
docker compose --profile measure run --rm flush-distribution-runner
```

The runners write `results/conformance-matrix.json` and `results/flush-distribution.json`. The December 11, 2026 conformance run passed 6/6 checks for all three backends; the repeated flush run passed 10/10 requests per backend.

## Measure a real browser

The browser test uses the Node server published on port 18081. `EventSource` behavior belongs to the browser, so running it against one conforming backend is enough; the raw contract matrix is the part that must be identical across backends.

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-capture.txt
python -m playwright install chromium
python lab/capture_browser_events.py --base http://127.0.0.1:18081 --out results/browser-events.json
```

Then regenerate the SVG charts:

```bash
python lab/render_results.py
```

Stop the lab when finished:

```bash
docker compose down
```

## Run a server locally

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

Each server listens on port 8000. Useful endpoints:

```bash
curl -N http://localhost:8000/canonical
curl -N http://localhost:8000/edge
curl -N http://localhost:8000/replay
```

Open `http://localhost:8000/` for the browser demo. The server deliberately closes the first `/replay` response after event 2. Chromium reconnects with `Last-Event-ID: 2`; the server replies with events 3 and 4. `/debug/replay-requests` exists only so the lab can prove which header the server received.

## What the checks prove

`conformance-matrix.json` compares live HTTP behavior, not source text:

- the response is `text/event-stream` without an application-set `Connection: keep-alive` header;
- `/canonical` produces byte-identical output in all three runtimes;
- the first canonical frame arrives hundreds of milliseconds before the delayed final frame, so writes are actually flushed;
- `flush-distribution.json` repeats that timing measurement 10 times per backend instead of relying on one lucky request;
- `/edge` preserves unknown fields, invalid `retry`, an ID containing NUL, and an incomplete final frame exactly as wire bytes;
- `/replay` closes after events 1–2 on the first request and emits only events 3–4 when the client sends `Last-Event-ID: 2`.

`browser-events.json` records what Chromium did with that contract: multiline `data` joined with `\n`, named events dispatched by type, comments ignored, invalid control fields handled according to the HTML specification, and a measured reconnect gap of 252.7 ms after `retry: 250` in the December 11, 2026 run.
