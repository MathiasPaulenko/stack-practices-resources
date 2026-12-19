# Contratos de consistencia para el teorema CAP — Companion

Evidencia reproducible y artefactos copiables para la [guía del teorema CAP](https://stackpractices.com/es/guides/cap-theorem-guide/) en StackPractices.

El centro de este companion no es una comparación de productos. Es un contrato de consistencia por operación más dos drills locales de partición: etcd muestra la opción del lado del consenso y Cassandra muestra la opción disponible pero divergente. Los transcripts, CSV de eventos, timelines renderizados y notas de fuentes usados por la guía están versionados en `results/`.

## Estructura

| Ruta | Qué contiene |
|---|---|
| `contracts/consistency-contract.blank.yml` | Contrato en blanco por operación para copiar antes de elegir CP, AP o un knob de base de datos. |
| `contracts/*.example.yml` | Contratos rellenados para ledger de pagos, reserva de inventario, feed de notificaciones, carrito de sesión y feature flags. |
| `labs/etcd/` | Drill de partición con etcd 3.5.16 en tres nodos y su Compose. |
| `labs/cassandra/` | Drill de partición con Cassandra 5.0.3 RF=3 en tres nodos, schema y Compose. |
| `examples/postgresql-consistency.core.conf` | Núcleo PostgreSQL copiado byte-verbatim inline en la guía. |
| `examples/postgresql.conf` | Ejemplo anotado de replicación síncrona para un primary que prefiere bloquear commits antes que confirmar sin réplica. |
| `examples/mongo_consistency.core.js` | Núcleo MongoDB copiado byte-verbatim inline en la guía. |
| `examples/mongo_consistency.js` | Ejemplo MongoDB anotado con write concern, read concern linearizable y lecturas en secundarios correctamente separados. |
| `results/` | Transcripts capturados, CSV de eventos, SVG bilingües del timeline, matriz de knobs y notas de incidentes. |
| `scripts/render_partition_timeline.py` | Renderiza los SVG desktop y mobile a partir de los CSV medidos. |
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

## Ejecutar los tests

```bash
python -m pytest tests/
```

Los tests cubren parsers, detección de errores de cqlsh, orden de bootstrap de Cassandra, referencias de evidencia de los contratos, núcleos de ejemplos byte-verbatim y renderer bilingüe. No arrancan Docker; los scripts de drill son el harness de integración.

## Caveats

- Esto es evidencia local en Docker, no un benchmark cloud ni un sustituto de tests de linearizability estilo Jepsen.
- `docker network disconnect` crea un corte total. No modela pérdida asimétrica de paquetes, latencia, enlaces inestables ni fallos parciales de servicio.
- En este dataset minúsculo, Cassandra repair puede terminar en menos de un segundo. No uses esa duración como estimación para producción.
- La matriz de knobs marca filas como `lab-verified` o `docs-verified`. Las filas documentales son exactamente eso: verificadas contra documentación primaria, no ejercitadas aquí.
