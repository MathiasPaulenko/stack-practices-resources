# Server-Sent Events en Go — Laboratorio Companion

Companion ejecutable de la receta [Server-Sent Events en Go](https://stackpractices.com/es/recipes/server-sent-events-go/) de StackPractices. No es un demo para copiar y pegar: es el laboratorio de medición detrás de cada afirmación de la página. El paquete `sse` es de calidad de producción; el binario `cmd/server` además sirve variantes deliberadamente rotas para poder medir los modos de fallo en vez de solo describirlos.

## Estructura

| Ruta | Propósito |
|------|-----------|
| `sse/event.go` | Encoder de eventos correcto según la spec: `data` multilínea, normalización CR/LF, validación de ID/nombre contra inyección |
| `sse/hub.go` | Hub de fan-out con colas acotadas por cliente y expulsión de consumidores lentos |
| `sse/replay.go` | Ring buffer con IDs monotónicos para replay vía `Last-Event-ID` |
| `sse/handler.go` | Handler SSE de producción: replay + dedupe, heartbeats, deadlines por escritura, manejo de errores de flush, cierre limpio. También el `NaiveHandler` deliberadamente roto para la comparación de churn |
| `sse/sse_test.go` | Suite de tests de streaming — `httptest.NewServer`, entrega incremental, replay, expulsión, chequeo de fugas de goroutines |
| `cmd/server` | Servidor del lab: handler correcto + variantes rotas, `/debug/stats` |
| `cmd/measure` | Cliente que registra exactamente cuándo llegan los bytes, por escenario |
| `cmd/churn` | Martillo de conexión/desconexión que mide la limpieza de goroutines |
| `cmd/slowclient` | Cliente con backpressure TCP que prueba la política de expulsión sobre una red real |
| `lab/` | Matriz Docker Compose: nginx con/sin buffering, variantes de middleware gzip, instancia con write-timeout |
| `results/` | Datasets medidos y gráficos generados a partir de ellos |

## Correr los tests

No hace falta Go instalado — todo corre en Docker:

```bash
docker run --rm -v "$PWD:/src" -w /src golang:1.25-alpine sh -c \
  "apk add --no-cache gcc musl-dev >/dev/null && CGO_ENABLED=1 go test -race -count=1 -v ./sse/"
```

(gcc/musl-dev hacen falta solo porque el detector de races requiere cgo.)

Con Go instalado localmente: `go test -race ./sse/`.

## Correr la matriz de fallos

```bash
cd lab
docker compose build
docker compose up -d server server-timeout server-flood nginx-buffered nginx-unbuffered
docker compose run --rm runner
```

El runner escribe un JSON por escenario en `results/` — ver el README en inglés o la receta para la lista completa de escenarios y qué demuestra cada uno.

## Endpoints del servidor del lab

| Endpoint | Comportamiento |
|----------|----------------|
| `/events` | Handler correcto con `X-Accel-Buffering: no` |
| `/events-no-xaccel` | Handler correcto sin el header (para exponer el comportamiento del proxy) |
| `/events-naive` | Handler roto: sin detección de desconexión ni limpieza — fuga goroutines |
| `/gzip-naive/events` | Handler correcto detrás de middleware gzip que no propaga `Flush` |
| `/gzip-aware/events` | Handler correcto detrás de middleware gzip con `Flush` + `Unwrap` |
| `/debug/stats` | Contador de goroutines y métricas del hub en JSON |

Knobs por entorno: `SSE_TICK_MS` (intervalo de broadcast), `SSE_WRITE_TIMEOUT_MS` (write timeout del servidor), `SSE_QUEUE`, `SSE_MAX_DROPS`.
