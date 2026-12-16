# Arquitectura event-driven — laboratorio de semántica multi-broker

Repositorio complementario de la receta de StackPractices
[Ejemplo de arquitectura event-driven en tres brokers](https://stackpractices.com/es/recipes/event-driven-architecture/).

No es una colección de hello-worlds de brokers. El laboratorio publica un batch fijo de seis eventos `OrderPlaced` compatibles con CloudEvents y mide qué cambia cuando el mismo evento de negocio pasa por Kafka, RabbitMQ y EventBridge/SQS: fan-out, orden bajo consumidores paralelos, reentrega, replay y tratamiento de mensajes venenosos.

## Qué incluye

| Ruta | Propósito |
| --- | --- |
| `docker-compose.yml` | Kafka 7.5.0, RabbitMQ 4.4.1, LocalStack 4.11.1 y un runner Java con Maven |
| `order_events.py` | Envelope CloudEvents canónico y validador compartido por el harness Python |
| `kafka_publisher.py` | Publicador Kafka en Python usado verbatim por el harness |
| `src/main/java/KafkaOrderPublisher.java` | Productor Kafka en Java para el mismo batch fijo |
| `rabbitmq_consumer.mjs` | Consumidor RabbitMQ en Node.js con acks manuales, hook de idempotencia y DLX |
| `eventbridge_producer.mjs` | Productor EventBridge en Node.js; funciona contra LocalStack con `LOCALSTACK_ENDPOINT` |
| `scripts/run_semantics_matrix.py` | Harness reproducible principal |
| `scripts/test_examples.py` | Smoke tests de los ejemplos JavaScript independientes |
| `scripts/render_semantics_matrix.py` | Genera CSV y SVG localizados desde el JSON medido |
| `scripts/render_failure_timeline.py` | Genera carriles temporales SVG localizados desde las trazas medidas de RabbitMQ/SQS |
| `results/` | Artefactos de evidencia estables generados por el harness |

## Ejecutar el laboratorio

```bash
python -m venv .venv
source .venv/bin/activate  # .venv\Scripts\activate en Windows
pip install -r requirements.txt
npm install

docker compose up -d kafka rabbitmq localstack
python scripts/run_semantics_matrix.py
python scripts/render_semantics_matrix.py
python scripts/render_failure_timeline.py
python scripts/test_examples.py
```

El harness recrea sus topics de Kafka y purga sus colas de RabbitMQ antes de medir. Con los contenedores sanos, la corrida suele tardar menos de un minuto.

## Productor Java

La implementación Java se compila y ejecuta dentro de Docker, así que no hace falta Maven local:

```bash
docker compose run --rm java-producer
```

Publica los mismos seis eventos en `orders.placed`. El harness principal recrea el topic al ejecutarse, así que los offsets del productor Java pueden cambiar si lo ejecutas sobre un topic que ya tiene mensajes.

## Artefactos de evidencia

- `results/run-transcript.txt` — transcripción compacta de la corrida medida.
- `results/kafka-drill.txt` — particiones, offsets, fan-out, reentrega duplicada, replay y copia a DLQ implementada por el consumer.
- `results/rabbitmq-drill.txt` — fan-out, orden de cola, reordenamiento de finalización con competing consumers, flag de reentrega y salida DLX.
- `results/eventbridge-drill.txt` — fan-out de EventBridge en LocalStack hacia dos colas SQS y reentrega SQS tras visibility timeout.
- `results/semantics-matrix.json` / `.csv` — matriz machine-readable con versiones de imágenes y clientes.
- `results/failure-timeline.json` — traza temporal medida de la carrera de workers RabbitMQ y la reentrega SQS.
- `results/rabbitmq-competition-trace.csv` / `results/sqs-redelivery-trace.csv` — trazas CSV detrás del timeline de fallos.
- `results/event-driven-architecture-semantics-matrix*.svg` — matrices desktop/mobile renderizadas en inglés y español.
- `results/event-driven-architecture-failure-timeline*.svg` — carriles temporales desktop/mobile renderizados en inglés y español.

La pata de EventBridge usa LocalStack. Demuestra localmente el fan-out gestionado y la reentrega de SQS; no sustituye una validación en una cuenta AWS de IAM, archiving ni cuotas de servicio.

## Input fijo

El input es determinista: seis eventos para `order-1001` y `order-1003`, secuencias 1–3 intercaladas, `time` fijo e ids estables. `semantics-matrix.json` no tiene campo `generatedAt` a propósito; la procedencia vive en `methodology.runDate` para que los datos sin cambios no ensucien el diff.
