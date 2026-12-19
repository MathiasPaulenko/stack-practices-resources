# Contratos de consistencia para el teorema CAP — Companion

Evidencia reproducible y artefactos copiables para la [guía del teorema CAP](https://stackpractices.com/es/guides/cap-theorem-guide/) en StackPractices.

El centro de este companion no es una comparación de productos. Es un contrato de consistencia por operación más dos drills locales de partición: etcd muestra la opción del lado del consenso y Cassandra muestra la opción disponible pero divergente. Los transcripts, CSV de eventos, timelines renderizados y notas de fuentes usados por la guía están versionados en `results/`.

## Estructura

| Ruta | Qué contiene |
|---|---|
| `contracts/consistency-contract.blank.yml` | Contrato en blanco por operación para copiar antes de elegir CP, AP o un knob de base de datos. |
| `contracts/*.example.yml` | Contratos rellenados para ledger de pagos, reserva de inventario, feed de notificaciones, carrito de sesión y feature flags. |
| `labs/etcd/` | Drill de partición con etcd 3.5.16 en tres nodos, probe de latencia de lectura y Compose. |
| `labs/cassandra/` | Drill de partición con Cassandra 5.0.3 RF=3 en tres nodos, schema y Compose. |
| `examples/postgresql-consistency.core.conf` | Núcleo PostgreSQL copiado byte-verbatim inline en la guía. |
| `examples/postgresql.conf` | Ejemplo anotado de replicación síncrona para un primary que prefiere bloquear commits antes que confirmar sin réplica. |
| `examples/mongo_consistency.core.js` | Núcleo MongoDB copiado byte-verbatim inline en la guía. |
| `examples/mongo_consistency.js` | Ejemplo MongoDB anotado con write concern, read concern linearizable y lecturas en secundarios correctamente separados. |
| `results/` | Transcripts capturados, CSV de eventos, mediciones de latencia, SVG bilingües, matriz de knobs y notas de incidentes. |
| `scripts/render_partition_timeline.py` | Renderiza los SVG desktop y mobile del timeline a partir de los CSV medidos. |
| `scripts/render_etcd_read_latency.py` | Renderiza los SVG desktop y mobile de distribución a partir del resumen medido de latencia etcd. |
| `tests/` | Tests de parsers, contratos, topología Compose y renderer. |

## Requisitos

- Docker Desktop u otro Docker Engine con Compose v2
- Python 3.10+
- PyYAML y pytest para la suite de tests

El laboratorio de Cassandra levanta tres contenedores JVM con `MAX_HEAP_SIZE=512M` cada uno. La primera ejecución puede tardar varios minutos porque los nodos hacen bootstrap de uno en uno para evitar colisiones de tokens.

## Ejecutar el drill de partición con etcd

Desde este directorio:

```bash
python labs/etcd/run_etcd_partition.py
```

El script resetea solo el proyecto Compose `cap-etcd-lab`, aísla `cap-etcd3`, escribe a través de la mayoría de dos nodos, prueba lecturas linearizable y serializable en la minoría, reconecta la red y verifica que el miembro se pone al día. Escribe:

```text
results/etcd-partition-YYYYMMDD.txt
results/etcd-partition-events.csv
```

Usa `--keep-running` si quieres inspeccionar el clúster después.

## Medir la latencia de lectura de etcd

```bash
python labs/etcd/probe_etcd_read_latency.py
```

El probe resetea solo el proyecto Compose `cap-etcd-lab`, escribe una key, identifica al líder y ejecuta lecturas linearizable/serializable alternadas por pares contra los tres miembros a través del gateway HTTP JSON de etcd. El cliente corre en un contenedor `python:3.12-slim` de vida corta dentro de `cap_etcdnet` y reutiliza una conexión keep-alive por miembro, así el arranque de procesos y el overhead de `docker exec` no tapan la medición. Escribe:

```text
results/etcd-read-latency-YYYYMMDD.csv
results/etcd-read-latency-YYYYMMDD.json
```

Por defecto toma 500 muestras medidas por modo y miembro tras 30 pares de calentamiento. Trata las cifras como evidencia Docker local sobre el coste de coordinación, no como un benchmark de producción.

## Ejecutar el drill de partición con Cassandra

```bash
python labs/cassandra/run_cassandra_partition.py
```

El script resetea solo el proyecto Compose `cap-cassandra-lab`, crea un keyspace single-DC con `SimpleStrategy` y RF=3, aísla `cap-cassandra3` y espera hasta que ese nodo marca caídos a los otros dos. Después escribe la misma key con `ONE` en ambos lados, lee ambas versiones, prueba `QUORUM` en una key separada, reconecta la red, ejecuta `nodetool repair` y comprueba la convergencia. Escribe:

```text
results/cassandra-partition-YYYYMMDD.txt
results/cassandra-partition-events.csv
```

El harness usa timestamps explícitos para que el ganador de last-write-wins sea inspeccionable. Es un control de laboratorio, no una recomendación para escrituras de aplicación. Además, un timeout de escritura en Cassandra no demuestra rollback; la prueba QUORUM usa una key separada precisamente para que una escritura expirada que sí llegó a una réplica no contamine la key divergente.

## Regenerar el timeline

```bash
python scripts/render_partition_timeline.py
```

Lee `results/etcd-partition-events.csv` y `results/cassandra-partition-events.csv`, y escribe cuatro SVG:

```text
results/cap-partition-timeline.svg
results/cap-partition-timeline.es.svg
results/cap-partition-timeline-mobile.svg
results/cap-partition-timeline-mobile.es.svg
```

Los SVG son visualizaciones de datos, no diagramas conceptuales. Si cambian los drills, regenéralos en lugar de editar el SVG a mano.

## Regenerar el gráfico de latencia

```bash
python scripts/render_etcd_read_latency.py
```

Lee el `results/etcd-read-latency-*.json` más reciente y escribe cuatro SVG:

```text
results/cap-etcd-read-latency.svg
results/cap-etcd-read-latency.es.svg
results/cap-etcd-read-latency-mobile.svg
results/cap-etcd-read-latency-mobile.es.svg
```

## Ejecutar los tests

```bash
python -m pytest tests/
```

Los tests cubren parsers, detección de errores de cqlsh, orden de bootstrap de Cassandra, referencias de evidencia de los contratos, núcleos de ejemplos byte-verbatim, estadística de latencia y renderers bilingües. No arrancan Docker; los scripts de drill y probe son los harnesses de integración.

## Caveats

- Esto es evidencia local en Docker, no un benchmark cloud ni un sustituto de tests de linearizability estilo Jepsen.
- `docker network disconnect` crea un corte total. No modela pérdida asimétrica de paquetes, latencia, enlaces inestables ni fallos parciales de servicio.
- En este dataset minúsculo, Cassandra repair puede terminar en menos de un segundo. No uses esa duración como estimación para producción.
- La matriz de knobs marca filas como `lab-verified` o `docs-verified`. Las filas documentales son exactamente eso: verificadas contra documentación primaria, no ejercitadas aquí.
