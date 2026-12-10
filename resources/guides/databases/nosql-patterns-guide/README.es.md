# Laboratorio de modelado NoSQL

Companion de [Patrones de Modelado y Diseño de Esquemas NoSQL](https://stackpractices.com/es/guides/nosql-patterns-guide/).

El laboratorio parte de una sola carga de procesamiento de pedidos y plantea una pregunta más útil que «¿qué base de datos es mejor?»: ¿qué forma física necesita cada patrón de acceso y dónde deja de ser barata?

## Qué incluye

- `access-pattern-ledger.json`: los cinco patrones de acceso que gobiernan todos los modelos.
- `schemas/`: artefactos de modelado físico para MongoDB, Cassandra, DynamoDB y Neo4j.
- `scripts/measure_mongo_embedding.py`: compara eventos embebidos con eventos referenciados en MongoDB.
- `scripts/measure_redis_memory.py`: compara dos diseños de claves de reserva en Redis con `MEMORY USAGE`.
- `scripts/migrate_embedded_events.py`: migración pequeña de referencia desde eventos embebidos hacia una colección separada.
- `results/`: datos medidos en JSON y gráficos SVG generados.
- `decision-record-template.md`: decision record exportable usado en la guía.

Los servicios de Cassandra, DynamoDB Local y Neo4j están en `docker-compose.yml` bajo el perfil `schema-lab` para probar sus artefactos localmente. El experimento medido usa solo MongoDB y Redis.

## Ejecutarlo

Requisitos: Docker, Docker Compose y Python 3.11+.

```bash
python -m pip install -r requirements.txt
docker compose up -d mongo redis
python scripts/run_measurements.py
```

Los scripts escriben resultados nuevos en `results/` y regeneran gráficos SVG desktop/mobile en inglés y español.

## Qué midió esta ejecución

Entorno: Docker Desktop local en Windows, MongoDB 8.0, Redis 8.2, drivers de Python, 15 repeticiones por medición. Estos números evidencian un trade-off de diseño en este harness; no son benchmarks de fabricantes.

| Decisión de patrón de acceso | Observación en esta ejecución |
|---|---:|
| MongoDB con eventos embebidos, 10 eventos por pedido | 1.778 bytes por documento; update mediano de 0,719 ms |
| MongoDB con eventos embebidos, 2.500 eventos por pedido | 368.622 bytes por documento; update mediano de 1,603 ms |
| MongoDB con eventos referenciados, 2.500 eventos | insert + update de contador mediano de 1,294 ms |
| Carrito Redis como string JSON | media de 304 bytes por clave |
| Carrito Redis como hash con items en JSON | media de 616 bytes por clave |

El cruce de MongoDB es la parte interesante: con pocos eventos, escribir embebido era más barato porque era un solo update. Al crecer el array, añadir elementos pasó a costar más que las dos escrituras del modelo referenciado. Redis muestra la trampa contraria: un hash no es automáticamente eficiente en memoria cuando el overhead de campos y objetos supera el ahorro.

## Reproducir con cuidado

Ejecuta la suite más de una vez antes de citar cifras. La medición en Docker local depende de la carga del host, el filesystem y el batching del driver. Conserva el JSON junto al gráfico para que cualquiera pueda revisar la metodología en lugar de confiar en una imagen aislada.
