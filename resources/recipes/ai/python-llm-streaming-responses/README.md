# Streaming OpenAI Responses API through FastAPI SSE

Companion lab for the StackPractices recipe. Everything runs offline against a
deterministic fake of the OpenAI Responses API — no API key or network access
to OpenAI is needed. Pointing the same relay at the real API only requires
unsetting `OPENAI_BASE_URL` and providing a real key.

## What is here

| File | Role |
| --- | --- |
| `server.py` | The recipe artifact: FastAPI native SSE relay for the Responses API |
| `sse-parser.js` | Incremental browser SSE parser (chunk-boundary safe, comments, multi-line data) |
| `stream-chat.js` | Browser client: fetch streaming + parser + terminal-event semantics |
| `fake_upstream.py` | Deterministic offline fake of `POST /v1/responses` streaming |
| `manual_server.py` | Broken-control: the classic manual `StreamingResponse` tutorial snippet |
| `gzip_app_server.py` | Lab control: relay behind Starlette `GZipMiddleware` |
| `measure_stream.py` | Measurement harness: spawns the stack, runs 4 scenarios, writes `results/` |
| `nginx/nginx.conf` | nginx proxy configuration for the proxy scenario |
| `tests/` | pytest integration tests (relay contract) + node:test parser/client tests |

## Quick start

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt   # Windows
# .venv/bin/pip install -r requirements.txt     # Linux/macOS

# integration tests (relay contract, offline)
.venv/Scripts/python -m pytest

# browser parser/client tests
node --test

# full measurement harness (~90 seconds, needs Docker for the nginx scenario)
.venv/Scripts/python measure_stream.py
```

## What the harness measures

1. **normal** — end-to-end contract: first-token latency, token count, usage
   payload with real token numbers, terminal `completed` event.
2. **heartbeat** — the upstream goes silent for 16.5 s; FastAPI's native SSE
   keep-alive sends a `: ping` comment at 15 s and the stream survives.
3. **cancel** — the client closes after 3 tokens of a 40-token generation;
   the cancellation chain reaches the upstream in ~1 ms and generation stops
   instead of draining to completion.
4. **proxy** — the stream is proxied through nginx (Docker) with default
   buffering and with gzip of `text/event-stream` enabled; first-token latency
   is compared against the direct connection and the protective headers are
   verified end-to-end.

Results land in `results/`: per-scenario JSONL timelines in `results/raw/`,
the upstream server-side log, `summary.csv` and `methodology.json` with the
oracle outcomes.

## Running against the real OpenAI API

```bash
export OPENAI_API_KEY=sk-...
unset OPENAI_BASE_URL
uvicorn server:app --port 8788
curl -N -X POST http://127.0.0.1:8788/chat/stream \
  -H 'Content-Type: application/json' \
  -d '{"message": "explain sse in one paragraph"}'
```
