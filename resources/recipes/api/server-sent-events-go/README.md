# Server-Sent Events in Go — Companion Lab

Runnable companion for the [Server-Sent Events in Go](https://stackpractices.com/recipes/server-sent-events-go/) recipe on StackPractices. This is not a copy-paste demo: it is the measurement lab behind every claim on the page. The `sse` package is production-grade; the `cmd/server` binary also serves deliberately broken variants so the failure modes can be measured, not just described.

## Layout

| Path | Purpose |
|------|---------|
| `sse/event.go` | Spec-correct event encoder: multiline `data`, CR/LF normalization, injection-safe ID/name validation |
| `sse/hub.go` | Fan-out hub with bounded per-client queues and slow-consumer eviction |
| `sse/replay.go` | Ring buffer with monotonic IDs for `Last-Event-ID` replay |
| `sse/handler.go` | Production SSE handler: replay + dedupe, heartbeats, per-write deadlines, flush error handling, graceful eviction/shutdown. Also the deliberately broken `NaiveHandler` used for the churn comparison |
| `sse/sse_test.go` | Streaming test suite — `httptest.NewServer`, incremental delivery, replay, eviction, goroutine leak check |
| `cmd/server` | Lab server: correct handler + broken variants, `/debug/stats` |
| `cmd/measure` | Client that records exactly when bytes arrive, per scenario |
| `cmd/churn` | Connect/disconnect hammer measuring goroutine cleanup |
| `cmd/slowclient` | TCP-backpressure client proving the eviction policy over a real network |
| `lab/` | Docker Compose matrix: nginx buffered/unbuffered, gzip middleware variants, write-timeout instance |
| `results/` | Measured datasets and charts generated from them |

## Run the tests

No local Go installation needed — everything runs in Docker:

```bash
docker run --rm -v "$PWD:/src" -w /src golang:1.25-alpine sh -c \
  "apk add --no-cache gcc musl-dev >/dev/null && CGO_ENABLED=1 go test -race -count=1 -v ./sse/"
```

(gcc/musl-dev are only needed because the race detector requires cgo.)

With a local Go toolchain: `go test -race ./sse/`.

## Run the failure matrix

```bash
cd lab
docker compose build
docker compose up -d server server-timeout server-flood nginx-buffered nginx-unbuffered
docker compose run --rm runner
```

The runner writes one JSON per scenario into `results/`:

- `matrix-direct.json` — correct handler, no proxy: incremental delivery baseline
- `matrix-nginx-buffered.json` — nginx default buffering, no `X-Accel-Buffering` header: fine in nginx 1.27 with an HTTP/1.1 upstream
- `matrix-nginx-xaccel.json` — same nginx, but the app sends `X-Accel-Buffering: no`
- `matrix-nginx-unbuffered.json` — nginx with `proxy_buffering off`
- `matrix-gzip-naive.json` / `matrix-gzip-aware.json` — gzip middleware without/with `Flush` propagation
- `matrix-write-timeout.json` — correct handler survives `http.Server{WriteTimeout: 5s}` by re-arming the write deadline per write
- `matrix-write-timeout-naive.json` — same server, naive handler: the stream dies on the deadline
- `matrix-nginx-legacy.json` — HTTP/1.0 upstream with buffering: zero bytes in twelve seconds — the real trap
- `matrix-nginx-legacy-unbuffered.json` — same HTTP/1.0 upstream with `proxy_buffering off`: flows
- `churn-correct.json` / `churn-naive.json` — goroutines before/after 30 connect/disconnect cycles
- `slow-consumer.json` — a client that stops reading, server-side drops and eviction timestamps
- `replay-first.json` / `replay-resume.json` — client-side timings of a reconnect with `Last-Event-ID`: the missed frames land in the first millisecond
- `replay-capture.txt` — readable transcript of the same replay experiment
- `goroutine-dump-naive.txt` — `net/http/pprof` goroutine dump taken with 30 dead clients attached: all of them parked at the same line
- `sse-proxy-stream.gif` / `sse-proxy-stream.cast` — asciinema recording of a tmux split: wget through the HTTP/1.0-upstream buffered nginx (frozen) vs the unbuffered one (streaming). Rebuilt by `lab/capture-terminal-gif.sh` + `lab/Dockerfile.capture`
- `conncost.json` — heap and goroutine cost of 100/500/1000/2000 concurrent idle connections: a flat ~17 KB and 2 goroutines per connection (`cmd/conncost`)
- `sse-connection-cost.svg` — chart generated from it
- `browser-connlimit.json` — browser-side proof of the 6-connections-per-host limit: 8 EventSource streams in one page, streams 7-8 stalled until streams 1-2 closed. `sse-browser-connlimit-stalled.png` is the mid-test screenshot, `sse-browser-connlimit-after.png` the post-release state. The test page is served by the lab itself at `/labtest/connlimit.html` (`cmd/server/connlimit.html`); capture dataset + both screenshots in one deterministic run with `python lab/capture-browser-connlimit.py` (Python + Playwright) against the published `127.0.0.1:18080` port — automation roundtrips are seconds-scale, so the script polls in-page time instead of guessing

To poke at it manually while the lab is up:

```bash
docker compose exec server wget -q -O- http://nginx-buffered/events-no-xaccel   # events every second (nginx 1.27, h1.1 upstream)
docker compose exec server wget -q -O- http://nginx-legacy/events-no-xaccel    # nothing arrives: HTTP/1.0 upstream + buffering
```

## Endpoints on the lab server

| Endpoint | Behavior |
|----------|----------|
| `/events` | Correct handler with `X-Accel-Buffering: no` |
| `/events-no-xaccel` | Correct handler without the header (to expose proxy behavior) |
| `/events-naive` | Broken handler: no disconnect detection, no cleanup — leaks goroutines |
| `/gzip-naive/events` | Correct handler behind gzip middleware that doesn't propagate `Flush` |
| `/gzip-aware/events` | Correct handler behind gzip middleware with `Flush` + `Unwrap` |
| `/debug/stats` | Goroutine count and hub metrics as JSON |

Environment knobs: `SSE_TICK_MS` (broadcast interval), `SSE_WRITE_TIMEOUT_MS` (server write timeout), `SSE_QUEUE`, `SSE_MAX_DROPS`.
