# Laboratorio de modelado NoSQL

Companion de [Patrones de Modelado y Diseño de Esquemas NoSQL](https://stackpractices.com/es/guides/nosql-patterns-guide/).

El laboratorio parte de una sola carga de procesamiento de pedidos y plantea una pregunta más útil que «¿qué base de datos es mejor?»: ¿qué forma física necesita cada patrón de acceso y dónde deja de ser barata?

## Qué incluye

- `access-pattern-ledger.json`: los cinco patrones de acceso que gobiernan todos los modelos.
- `schemas/`: artefactos de modelado físico para MongoDB, Cassandra, DynamoDB y Neo4j.
- `scripts/measure_mongo_embedding.py`: compara escrituras de eventos embebidos con escrituras referenciadas en MongoDB.
- `scripts/measure_mongo_read_shapes.py`: compara lecturas de historial completo y reciente en ambos modelos de MongoDB.
- `scripts/measure_redis_memory.py`: compara dos diseños de claves de reserva en Redis con `MEMORY USAGE`.
- `scripts/capture_cassandra_evidence.py`: captura salida real de `cqlsh` para la query acotada y el rango rechazado sobre la partition key.
- `scripts/seed_neo4j_fraud_graph.py`: siembra el grafo determinista de vecindario de fraude y registra la salida del traversal acotado.
- `scripts/render_cassandra_cqlsh_gif.py`: renderiza la transcripción capturada de Cassandra como GIF bilingüe de terminal.
- `scripts/optimize_visual_evidence.py`: recorta y comprime la evidencia capturada de Redis Insight y Neo4j Browser.
- `scripts/migrate_embedded_events.py`: migración pequeña de referencia desde eventos embebidos hacia una colección separada.
- `results/`: datos medidos en JSON, transcripciones crudas, evidencia visual capturada y assets SVG/GIF generados.
- `decision-record-template.md`: decision record exportable usado en la guía.

Los servicios de Cassandra, DynamoDB Local y Neo4j están en `docker-compose.yml` bajo el perfil `schema-lab` para probar sus artefactos localmente. Redis Insight está bajo el perfil `visual-evidence`. Los experimentos de latencia usan solo MongoDB y Redis; las capturas de Cassandra y Neo4j usan los servicios opcionales del laboratorio.

## Ejecutarlo

Requisitos: Docker, Docker Compose y Python 3.11+.

```bash
python -m pip install -r requirements.txt
docker compose up -d mongo redis
python scripts/run_measurements.py
```

Los scripts escriben resultados nuevos en `results/` y regeneran gráficos SVG desktop/mobile en inglés y español.

Para capturar también la evidencia de Cassandra:

```bash
docker compose --profile schema-lab up -d cassandra neo4j
python scripts/capture_cassandra_evidence.py
python scripts/seed_neo4j_fraud_graph.py
python scripts/render_cassandra_cqlsh_gif.py
python scripts/generate_charts.py
```

La captura de Cassandra siembra filas deterministas, escribe `results/cassandra-query-validation.json`, conserva la salida cruda de terminal en `results/cassandra-query-validation.txt` y renderiza tanto el SVG estilo terminal como el GIF bilingüe. La semilla de Neo4j escribe `results/neo4j-fraud-graph-evidence.*`; la captura de Neo4j Browser usa ese grafo con una variante `RETURN path` para hacer visible la topología.

Para la evidencia visual de Redis, levanta Redis Insight, vuelve a sembrar memoria y conecta la UI a `redis://default@host.docker.internal:6379/15`. La captura publicada filtra `cart:*:00000` para que el propio Redis informe los dos tamaños por clave:

```bash
docker compose --profile visual-evidence up -d redis-insight
python scripts/measure_redis_memory.py
# abre http://localhost:5540
```

Después de reemplazar los PNG crudos en `results/`, ejecuta `python scripts/optimize_visual_evidence.py` para regenerar los recortes WebP publicados.

## Qué midió esta ejecución

Entorno: Docker Desktop local en Windows, MongoDB 8.0, Redis 8.2, drivers de Python, 15 repeticiones por medición. Estos números evidencian un trade-off de diseño en este harness; no son benchmarks de fabricantes.

| Decisión de patrón de acceso | Observación en esta ejecución |
|---|---:|
| MongoDB con eventos embebidos, 10 eventos por pedido | 1.778 bytes por documento; update mediano de 0,752 ms |
| MongoDB con eventos embebidos, 2.500 eventos por pedido | 368.622 bytes por documento; update mediano de 2,099 ms |
| MongoDB con eventos referenciados, 2.500 eventos | insert + update de contador mediano de 1,283 ms |
| Lectura embebida de MongoDB, 2.500 eventos | lectura completa mediana de 1,882 ms; `$slice` de últimos 20 en 0,839 ms |
| Lectura referenciada de MongoDB, 2.500 eventos | historial completo mediano de 5,399 ms; últimos 20 en 1,095 ms |
| Query de historial en Cassandra | la query acotada devolvió 3 filas sembradas; `day >=` fue rechazada sin `ALLOW FILTERING` |
| Traversal de fraude en Neo4j | el recorrido acotado devolvió la dirección, el dispositivo, dos clientes y el instrumento de pago sembrados |
| Carrito Redis como string JSON | media de 304 bytes por clave |
| Carrito Redis como hash con items en JSON | media de 616 bytes por clave |

El cruce de MongoDB es la parte interesante: con pocos eventos, escribir embebido era más barato porque era un solo update. Al crecer el array, añadir elementos pasó a costar más que las dos escrituras del modelo referenciado. El experimento de lectura añade la otra mitad del trade-off: el historial referenciado completo se encareció al recomponer más eventos, mientras las lecturas acotadas de eventos recientes se mantuvieron comparativamente planas. Cassandra aporta otro tipo de evidencia: la propia base de datos rechaza un rango sobre el `day` de la partition key salvo que el cliente acepte filtering explícitamente. Redis muestra la trampa contraria de memoria: un hash no es automáticamente eficiente cuando el overhead de campos y objetos supera el ahorro.

## Reproducir con cuidado

Ejecuta la suite más de una vez antes de citar cifras. La medición en Docker local depende de la carga del host, el filesystem y el batching del driver. Conserva el JSON junto al gráfico para que cualquiera pueda revisar la metodología en lugar de confiar en una imagen aislada.
