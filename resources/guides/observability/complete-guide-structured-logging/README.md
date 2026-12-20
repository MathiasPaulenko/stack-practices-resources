# Structured Logging — Runnable Examples

Companion to [Structured Logging: JSON Logs, Correlation IDs, Aggregation](https://stackpractices.com/guides/complete-guide-structured-logging/).

## Contents

| File | What it shows |
|---|---|
| `logging_config.py` | structlog setup with service/env injection via `bind_contextvars`, callsite params, JSON renderer, and stdlib handler routing |
| `middleware.py` | Starlette `CorrelationIdMiddleware` — generates/propagates `X-Request-ID`, binds `request_id`/`user_id` to structlog contextvars |
| `order_service.py` | Business-logic logging with snake_case event names and structured fields |
| `logger.ts` | pino config — ISO timestamps, level formatting, `mixin` + `AsyncLocalStorage` for automatic correlation, `redact.paths` |
| `middleware.ts` | Express correlation middleware — `AsyncLocalStorage.run` scoping, request timing |
| `service.ts` | pino child loggers with bound `service` field |
| `CorrelationIdFilter.java` | Servlet filter putting `request_id`/`user_id` into MDC with the mandatory `MDC.clear()` in `finally` |
| `logback.xml` | `LogstashEncoder` config — JSON output with service/env custom fields |
| `docker-compose-elk.yml` + `logstash.conf` | Elasticsearch + Logstash + Kibana stack that parses JSON from Filebeat |
| `docker-compose-loki.yml` + `promtail-config.yml` | Loki + Grafana + Promtail with a JSON pipeline — labels kept to low cardinality |
| `extras/python-stdlib-async-redaction/` | Zero-dependency stdlib JSON formatter, structlog redaction processor that also scrubs card patterns in strings, queue-based non-blocking logging, and pytest coverage |
| `extras/nodejs-pino-sampling/logging_pino.js` | pino endpoint sampling with health-check exclusion |
| `extras/go-correlation-middleware/correlation_middleware.go` | Go `X-Request-ID` propagation middleware snippet |
| `extras/fluent-bit-loki/fluent-bit.conf` | Minimal Fluent Bit tail-to-Loki pipeline for JSON logs |
| `extras/production-logging-libraries/` | Runnable production-logging variants outside the guide's main stack: Loguru rotation/retention/async, Winston size rotation, and SLF4J parameterized logging with MDC |

## Run the Python example

```bash
pip install -r requirements.txt
python logging_config.py
```

Emits two JSON lines showing the injected `service`/`env` fields and the bound `request_id`/`user_id`.

Run the migrated implementation tests:

```bash
cd extras/python-stdlib-async-redaction
pytest test_structured_logging.py
```

## Spin up an aggregation stack

```bash
# ELK — Elasticsearch on :9200, Kibana on :5601, Logstash beats input :5044
docker compose -f docker-compose-elk.yml up

# Loki — Grafana on :3000 (admin/admin), Loki on :3100
docker compose -f docker-compose-loki.yml up
```

Point your app's log output at `/var/log/app/*.log` (promtail) or Filebeat → Logstash `:5044` (ELK), then query with KQL or LogQL as shown in the guide.
