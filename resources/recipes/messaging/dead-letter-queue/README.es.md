# Laboratorio de dead letter queues

Código companion de la receta de dead letter queues de StackPractices.

No es una colección de snippets sueltos. `scripts/run-lab.sh` levanta LocalStack, RabbitMQ 4 y Kafka 4.4.0, publica el mismo pedido inválido en cada sistema y guarda lo que llega realmente a la DLQ.

## Qué cubre el laboratorio

- **Amazon SQS en LocalStack**: cola standard con `maxReceiveCount=3`, `VisibilityTimeout=2` y redrive policy.
- **RabbitMQ 4**: cola quorum con dead-letter exchange controlado por política y `delivery-limit=3`.
- **Kafka consumer group clásico**: dead-letter topic gestionado por el cliente con headers de error explícitos.
- **Kafka share group**: DLQ broker-side con Kafka 4.4, `share.version=2`, `AcknowledgeType.REJECT` explícito y `errors.deadletterqueue.copy.record.enable=true`.

Kafka Connect aparece en la receta como variante documentada, pero no forma parte del laboratorio ejecutable.

## Requisitos

- Docker con Docker Compose
- Python 3.11+
- Paquetes Python: `pika` y `boto3`

```bash
python -m pip install pika boto3
```

Los clientes Kafka se compilan y ejecutan dentro de la imagen Docker de Maven; no hace falta un JDK local.

## Ejecutar el experimento

```bash
bash scripts/run-lab.sh
```

El script recrea los contenedores locales, ejecuta los cuatro experimentos y deja los artefactos medidos en `results/`. Al terminar elimina el proyecto Docker Compose.

## Salidas importantes

- `results/rabbitmq-result.json` — entregas observadas, `x-delivery-count` y headers reales de `x-death`.
- `results/sqs-result.json` — receive counts antes del redrive y atributos preservados en la DLQ.
- `results/kafka-classic-dlq-output.txt` — registro del DLT gestionado por cliente con headers personalizados.
- `results/kafka-share-dlq-output.txt` — registro DLQ escrito por el broker con headers `__dlq.errors.*`.
- `results/evidence-matrix.json` — dataset normalizado usado por el artículo.
- `results/evidence-matrix.md` — tabla comparativa en Markdown.
- `results/dlq-capability-matrix.svg` y `results/dlq-capability-matrix-mobile.svg` — visualizaciones generadas desde el dataset medido. Las variantes `.es.svg` contienen la misma evidencia con etiquetas en español.

## Resultados medidos que conviene releer

La cola quorum de RabbitMQ entregó el mensaje tóxico cuatro veces con `delivery-limit=3`: la cuarta entrega traía `x-delivery-count=3` y el siguiente rechazo lo envió a la DLQ con `x-first-death-reason=delivery_limit`.

El laboratorio de share groups también expone una trampa de Kafka con un solo broker: sin `share.coordinator.state.topic.replication.factor=1` y `share.coordinator.state.topic.min.isr=1`, los consumidores entran al share group pero nunca reciben registros porque el topic interno `__share_group_state` no puede crearse. El Docker Compose configura ambos valores deliberadamente.

## Mapa de archivos

- `fixtures/poison-order.json` — payload inválido usado en todos los brokers.
- `experiments/rabbitmq_dlx_experiment.py` — experimento RabbitMQ con política/quorum.
- `experiments/sqs_redrive_experiment.py` — experimento SQS redrive contra LocalStack.
- `experiments/kafka/src/main/java/com/stackpractices/dlq/ClassicDltExperiment.java` — implementación DLT con consumer group clásico.
- `experiments/kafka/src/main/java/com/stackpractices/dlq/ShareGroupDlqExperiment.java` — share consumer que rechaza explícitamente el registro tóxico.
- `scripts/run-lab.sh` — runner completo.
- `scripts/build-evidence-matrix.py` — generador del dataset y los SVG.

Los archivos de la raíz `sqs-dlq-setup.sh`, `rabbitmq_dlq_consumer.py` y `kafka_dlq_consumer.js` son ejemplos independientes más pequeños para quien solo necesita un broker. La evidencia medida sale de `experiments/` y `results/`.
