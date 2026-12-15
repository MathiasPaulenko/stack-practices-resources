# Go REST API with Gin and Middleware

Runnable companion for [Go REST API with Gin and Middleware](https://stackpractices.com/recipes/go-rest-api-gin/).

This repository is a small contract lab, not a full production template. It verifies how Gin v1.12.0 executes middleware, what `Next` and `Abort` really do, which responses the baseline returns, and how graceful shutdown treats an in-flight request.

## Files

- `main.go`: entry point and demo-token configuration.
- `app/app.go`: router wiring, trusted proxies, middleware order, health route, and protected API group.
- `middleware/`: request ID, structured logging, Bearer-token guard, and stable error envelope.
- `handlers/user.go`: health and user endpoints with JSON validation mapped to stable client errors.
- `server/server.go`: `http.Server` timeouts and graceful shutdown without `log.Fatalf` inside the serve goroutine.
- `lab/`: middleware, HTTP, logger, and shutdown probes.
- `cmd/evidence/`: evidence generator.
- `scripts/capture-evidence.sh`: runs the test suite and regenerates `evidence/`.
- `evidence/`: versioned outputs from Go 1.25.14 and Gin v1.12.0.

## Run the API

```bash
go mod download
go run .
```

The server listens on `http://localhost:8080`. Set `DEMO_BEARER_TOKEN` to replace the public local demo token.

```bash
curl http://localhost:8080/health

curl -H "Authorization: Bearer demo-token" \
  http://localhost:8080/api/v1/users

curl -X POST \
  -H "Authorization: Bearer demo-token" \
  -H "Content-Type: application/json" \
  -d '{"name":"alice","email":"alice@example.com","age":30}' \
  http://localhost:8080/api/v1/users
```

## Run tests and regenerate evidence

With a local Go toolchain:

```bash
sh scripts/capture-evidence.sh
```

With the pinned container image used for the committed evidence:

```bash
docker run --rm -v "$PWD:/src" -w /src golang:1.25.14-alpine sh scripts/capture-evidence.sh
```

The script writes `evidence/go-test-output.txt` and regenerates the JSON, Markdown, HTTP, logger, shutdown transcripts, and the bilingual SVG visuals derived from the measured data. Package timings in the test transcript are normalized. Shutdown timings are intentional measurements and can vary by a few milliseconds, so a rerun can update those timestamped artifacts while preserving the same contract.

## Scope notes

- The Bearer middleware is a request-filtering demonstration. It is not JWT validation, authorization, or a replacement for an identity provider.
- `/health` is intentionally outside `/api/v1`, so a liveness probe does not need a user credential.
- Rate limiting is out of scope here. A correct per-client limiter needs its own state lifecycle, and a multi-instance deployment needs shared state such as Redis.
- `SetTrustedProxies` trusts only loopback in this local baseline. Change that list to the exact proxy addresses in a real deployment; do not trust every proxy.
