# Runbook de Dead Letter Queue — Drill operativo multi-broker

Complemento del doc de StackPractices [Runbook de dead letter queue](https://stackpractices.com/es/docs/dead-letter-queue-runbook/).

Este repositorio contiene un drill de operaciones DLQ reproducible, no una simulación de broker. Carga seis fallos representativos en RabbitMQ 4.4.1, Kafka 4.4.0 y SQS sobre LocalStack 4.11.1, exporta el backlog antes de las operaciones destructivas, clasifica los mensajes, reenvía un canary y un batch controlado, documenta tres descartes, retiene un mensaje con riesgo de duplicado y verifica el estado final de los brokers. El seeding de RabbitMQ publica en la cola fuente y dead-letterea cada mensaje con un `basic.nack` requeue-false real, así que los headers `x-death`/`x-acquired-count` de los exports los genera el broker y no los escribe el fixture.

La salida medida es pequeña a propósito: seis mensajes por broker bastan para exponer la diferencia operativa entre profundidad visible de cola, custodia en exports, lag de replay en Kafka y retención del topic.

## Inicio rápido

Requiere Docker con Compose v2.

```bash
# Levanta los brokers aislados.
docker compose up -d localstack rabbitmq kafka

# Ejecuta el drill completo y regenera exports/results.
docker compose run --rm runner scripts/run_drill.py

# Ejecuta los tests de política para las reglas de clasificación.
docker compose run --rm runner -m pytest -q tests/test_classification.py

# Regenera los cuatro gráficos SVG de evidencia.
docker compose run --rm runner scripts/render_depth_timeline.py

# Elimina los contenedores y volúmenes efímeros.
docker compose down -v
```

Un drill correcto imprime `verification: pass`. Las salidas versionadas se midieron el 2026-12-26 en el mismo entorno Compose. Ejecuta el drill desde un estado limpio de Compose; si ya lo ejecutaste una vez, usa `docker compose down -v` antes de levantar otra vez los brokers porque los topics y offsets de consumer group de Kafka son stateful.

## Artefactos operativos

| Archivo | Propósito |
| --- | --- |
| `incident-card.md` / `incident-card.es.md` | Ficha de incidente copiable en inglés y español |
| `decision-record.md` / `decision-record.es.md` | Registro de aprobación de replay/discard/hold en inglés y español |
| `examples/incident-card-filled.md` | Ficha de incidente rellenada a partir del drill |
| `examples/decision-record-filled.md` | Registro de decisión rellenado a partir del drill |
| `monitoring/prometheus-rules.yaml` | Reglas de Prometheus para backlog accionable, edad, crecimiento RabbitMQ, lag Kafka y replay prolongado |
| `fixtures/drill-messages.json` | Fixture de seis fallos usado en todos los brokers |

## Salidas de evidencia

| Archivo | Qué registra |
| --- | --- |
| `exports/rabbitmq-backlog.jsonl` | Backlog de RabbitMQ exportado antes del replay selectivo |
| `exports/sqs-backlog.jsonl` | Backlog de SQS exportado antes del replay selectivo |
| `exports/kafka-backlog.jsonl` | Registros DLQ de Kafka exportados para la misma clasificación |
| `results/triage-inspection.json` | Muestra acotada de inspección por broker |
| `results/triage-summary.txt` | Resumen legible de clasificación y disposiciones |
| `results/run-events.jsonl` | Eventos operativos ordenados desde seed hasta verificación |
| `results/run-summary.json` | Depths finales, lag de replay Kafka, registros retenidos, metodología y caveats |
| `results/depth-samples.jsonl` | Serie de depth/lag por fase usada en los SVG |
| `results/promtool-check.txt` | Salida de validación `promtool` para las reglas de alerta |
| `results/captures/dlq-replay-terminal.mp4` | Grabación de terminal de la progresión classify/dry-run/canary/batch/re-ejecución idempotente |
| `results/captures/dlq-replay-terminal-poster.webp` | Frame poster de la grabación de terminal |
| `results/captures/rabbitmq-queues-post-closeout.webp` | Captura de la interfaz de administración con las profundidades de cola tras el cierre |
| `results/captures/rabbitmq-dlq-message-xdeath.webp` | Captura de la interfaz con los headers `x-death` generados por el broker en el mensaje retenido |

Los cuatro archivos `results/dlq-runbook-depth-timeline*.svg` son artefactos generados en variantes desktop/mobile e inglés/español. Están versionados para que el sitio pueda referenciar evidencia estable sin ejecutar JavaScript.

## Capturas de evidencia

La evidencia visual es reproducible; nada de esto es una captura manual. El orden importa porque cada paso consume estado del broker:

```bash
# 1. Ejecuta el drill canónico; RabbitMQ queda en el estado post-cierre.
docker compose run --rm runner scripts/run_drill.py

# 2. Captura la evidencia de la interfaz de administración (corre en el host, no en Compose).
#    Requiere: pip install playwright pillow && playwright install chromium
python scripts/capture_management_ui.py

# 3. Resiembra solo RabbitMQ para que la progresión de replay vuelva a ser visible.
docker compose run --rm runner scripts/seed_rabbitmq.py

# 4. Renderiza la grabación de terminal desde su tape versionado. Requiere vhs 2.x.
vhs scripts/dlq-replay-terminal.tape
```

## Herramienta de replay

`scripts/dlq_replay_tool.py` es la CLI operativa pequeña descrita en el artículo. Puede clasificar un export, hacer dry-run de una selección por categorías, reenviar exports de RabbitMQ/SQS con rate limits, procesar trabajo de replay Kafka por progreso commiteado y conservar estado reanudable. Ejemplo:

```bash
docker compose run --rm runner \
  scripts/dlq_replay_tool.py classify \
  --input exports/kafka-backlog.jsonl

docker compose run --rm runner \
  scripts/dlq_replay_tool.py rabbitmq-replay \
  --input exports/rabbitmq-backlog.jsonl \
  --categories transient_outage,schema_mismatch_fixed \
  --batch-size 1 \
  --rate-per-second 5 \
  --dry-run
```

La herramienta es una implementación de referencia endurecida, no un servicio de producción hospedado. Las credenciales de producción, la política de red, la validación de schema y la verificación downstream siguen perteneciendo al equipo operador.

## Caveats

- El comportamiento de SQS se ejercita contra LocalStack. El throughput y la semántica de tareas del redrive nativo de AWS se documentan en el artículo en lugar de afirmarse desde este drill.
- Los topics DLQ de Kafka retienen registros reenviados y descartados. El progreso del replay se mide por lag del consumidor de replay, no por tamaño del topic.
- El replay selectivo de RabbitMQ y SQS usa archivos de export porque ninguno de los brokers ofrece replay destructivo selectivo como primitiva.
- El servicio Kafka de Compose es un clúster de laboratorio de un solo nodo. No copies su configuración de replicación o controller a producción.
