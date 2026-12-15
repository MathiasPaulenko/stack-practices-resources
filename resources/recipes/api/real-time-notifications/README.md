# Real-Time Notifications: Multi-Instance Delivery Lab

Runnable companion for the [real-time notifications](https://stackpractices.com/recipes/real-time-notifications/) recipe on StackPractices.

This is not three unrelated WebSocket demos. The Node.js, FastAPI, and Spring Boot servers implement the same delivery contract: write durable entries first, publish through Redis pub/sub, keep a bounded Redis Stream per target, replay from a client cursor, and return an explicit gap when that cursor expired.

## Layout

| Path | Purpose |
|------|---------|
| `contract.js` | JavaScript replay/local-delivery core copied verbatim into the recipe |
| `contract.py` | Python replay/local-delivery core copied verbatim into the recipe |
| `src/main/java/com/stackpractices/notifications/NotificationContract.java` | Java replay/local-delivery core copied verbatim into the recipe |
| `server.js` | Node.js lab server built on `contract.js` |
| `server.py` | FastAPI lab server built on `contract.py` |
| `src/main/java/com/stackpractices/notifications/NotificationServer.java` | Spring Boot lab server built on `NotificationContract.java` |
| `client.html` / `client-core.mjs` | Browser client with cursor persistence and duplicate suppression |
| `publish.js` | Manual publisher that uses the HTTP write path instead of bypassing it |
| `lab/run.js` | Black-box scenarios for fan-out, replay, retention, authorization, and failover |
| `lab/test-client-core.mjs` | Mock WebSocket test for cursor persistence, dedupe, reconnect, and publish behavior |
| `lab/browser-check.cjs` | Real Chrome check for cursor persistence across a page close and reconnect; `--video` records the same run |
| `lab/measure-retention.cjs` | Measures Redis memory for capped per-target streams across several retention sizes |
| `lab/render_results.py` | Generates SVG evidence charts from the measured JSON |
| `results/` | Measured datasets, generated charts, and the browser replay capture |
| `docker-compose.yml` | Redis plus two independent instances of each backend |

## Run the full lab

Requires Docker with Compose, Node.js for the local harness and publisher, Python for the SVG renderer, and Chrome for the browser check. FFmpeg is needed only when recording the browser capture. The application servers run in containers, so they do not need a local Python, Node.js, or Java installation.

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

Use `node lab/browser-check.cjs` instead of `npm run capture:browser` when you only need the assertion and not the video.

`/health` checks Redis rather than merely reporting that the web process is alive.

The runner writes `results/delivery-matrix.json` and `results/reconnect-timeline.json`; the browser check writes `results/browser-replay.json`; the retention probe writes `results/retention-memory.json` and `results/retention-scaling.json`; the renderer writes the SVG charts. The December 15, 2026 run passed 27/27 black-box checks: 9 scenarios in each of the 3 runtimes.

Run only one backend while iterating:

```bash
node lab/run.js --backend=node
node lab/run.js --backend=python
node lab/run.js --backend=java
```

Stop the lab when finished:

```bash
docker compose down
```

## Try it manually

Open one of these URLs and use the buttons to connect and publish:

- Node A: <http://127.0.0.1:18101/>
- Node B: <http://127.0.0.1:18102/>
- Python A: <http://127.0.0.1:18111/>
- Python B: <http://127.0.0.1:18112/>
- Java A: <http://127.0.0.1:18121/>
- Java B: <http://127.0.0.1:18122/>

Or publish through the write API:

```bash
node publish.js room:orders "order 123 shipped"
PORT=18112 node publish.js room:orders "published through python-b"
```

The browser client stores the last notification id in `localStorage` and sends it as `lastSeen` on reconnect. Open the same target in A, close the page, publish through B, then reopen the page on A: the shared stream lets A replay a write accepted by B. Do not expect the cursor to move by opening the B port directly; different localhost ports are different browser origins. Browser failover across instances belongs behind one public origin or load balancer, while `lab/run.js` proves the wire-level cursor portability by supplying `lastSeen` itself.

## What the checks prove

`delivery-matrix.json` compares live behavior, not source similarity:

- a room message published through one instance reaches sockets attached to the other instance;
- `user:<id>` messages reach every matching connection for that user and not unrelated sockets on the same instance;
- an `ephemeral:*` message published while the client is offline is gone, which demonstrates the at-most-once pub/sub baseline;
- a durable `room:*` target replays only entries after `lastSeen` when the client reconnects;
- the same cursor works when the reconnect lands on the sibling instance;
- replay overlap is safe because the client deduplicates stable ids;
- when exact `MAXLEN` retention trims the cursor, the server returns `cursor-expired` instead of silently skipping history;
- a connection to another user's `user:*` target closes with code 4403;
- stopping one application instance does not destroy durable replay state, because the stream lives in Redis.

## Protocol summary

Publish through any instance:

```bash
curl -X POST http://127.0.0.1:18101/notify \
  -H 'content-type: application/json' \
  -d '{"target":"room:orders","text":"order shipped","type":"info"}'
```

Connect a client:

```text
ws://127.0.0.1:18102/ws?target=room:orders&user=alice&lastSeen=1797295158822-0
```

The server first sends a `connected` control message. Durable notifications look like this:

```json
{"type":"notification","id":"1797295158851-0","target":"room:orders","kind":"info","text":"order shipped","ts":1797295158851,"instance":"node-a"}
```

If the cursor is invalid or expired, the server sends:

```json
{"type":"gap","reason":"cursor-expired","target":"room:orders"}
```

## Operational boundary

The lab is intentionally small. It proves delivery semantics across instances; it does not implement production JWT verification, per-user authorization policies, consumer groups, end-to-end encryption, or a durable notification inbox. The `user` query parameter is a test identity hook so the multi-instance behavior can be exercised without hiding the delivery contract behind an auth integration. Replace that hook with real authentication before using the topology in production.
