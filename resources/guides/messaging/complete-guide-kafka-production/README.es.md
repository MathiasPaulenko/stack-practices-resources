# Kafka en Producción — Laboratorio medido de operación

Companion ejecutable de [Guía completa de Kafka en producción](https://stackpractices.com/es/guides/complete-guide-kafka-production/).

El laboratorio convierte consejos de operación de Kafka en drills de fallo. Arranca un cluster KRaft de tres nodos con Apache Kafka 4.4.0, escribe registros de sonda con timestamps, mata brokers y controllers, pausa réplicas, fuerza rebalances de consumer groups, reasigna particiones, aplica una quota de producer, verifica fronteras SASL/ACL y registra lo que vio el cliente. Los números no son SLO universales; son mediciones reproducibles desde Docker Desktop en Windows, útiles para entender forma y orden de magnitud antes de repetir los drills en tu propio entorno.

Ejecución actual versionada, medida el 2026-12-23 con Docker Server 29.10.1:

| Drill | Resultado |
|---|---|
| Failover de broker | En tres corridas, el primer ack posterior al kill en una partición afectada llegó entre 8,66 y 11,30s después de `docker kill`; la peor ventana de ack por partición fue de 9,40 a 11,94s. Con `acks=all`, idempotencia y delivery timeout de 20s no hubo entregas fallidas ni eventos de backpressure del producer. |
| Matriz de durabilidad | En una partición RF=2 con el follower pausado, `acks=1` confirmó 20/20 escrituras críticas y las 20 se perdieron silenciosamente después de matar al líder. Con `acks=all` más `min.insync.replicas=2`, las 20 escrituras fallaron visiblemente por timeout y ninguna se perdió en silencio. |
| Comparación de rebalance | Cuando un tercer miembro entró a un grupo de 12 particiones, el protocolo classic revocó el 100% de las particiones asignadas en ambas rondas. El protocolo consumer de KIP-848 revocó el 33%. Hueco medio de consumo grupal después del revoke: 119,38ms classic frente a 25,09ms consumer; los huecos baseline de un segundo fueron 23,07ms y 16,70ms. |
| Failover de controller | Después de matar el controller activo, una llamada admin `create topic` fue aceptada tras 17,26s. Las escrituras del plano de datos en brokers sobrevivientes siguieron funcionando: 1.151 escrituras, cero fallos y p99 de 25,92ms. |
| Reasignación de particiones | Mover un topic RF=2 de 101MB sin throttle tardó 2,88s y subió el p99 de escritura de 41,45ms a 1.323,65ms. El mismo movimiento con throttle de broker de 10MB/s tardó 6,71s, pero mantuvo el p99 en 471,23ms. Ninguna entrega falló. |
| Quota de noisy neighbor | Un producer ruidoso con registros de 16KiB bajó de 665,49 a 524,84 ack/s después de una quota `producer_byte_rate` de 2MiB/s y su p99 subió de 19,64ms a 791,19ms. El p99 del cliente baseline también subió durante el drenaje, de 31,63ms a 63,74ms: la quota protege al broker demorando trabajo, no hace desaparecer carga ya encolada. |
| Verificación de seguridad | Un drill SASL/ACL de un nodo pasó 10/10 checks: clientes plaintext no recibieron metadata usable, una password incorrecta falló autenticación, usuarios válidos sin ACLs recibieron `TopicAuthorizationException`, el acceso de escritura al topic no autorizó el consumer group y la identidad autorizada produjo y consumió exactamente después de agregar las ACLs de mínimo privilegio. |
| Ejemplo de capacidad | Para 20.000 eventos/s de 900 bytes promedio, RF=3, retención de 7 días, ratio de compresión 0,35, read fan-out 3 y 30% de headroom, la calculadora estima 2.421,89GiB por broker en seis brokers y 36,05MiB/s de throughput total de red. |

El resultado de quota necesita un caveat operativo: las quotas de cliente de Kafka se aplican por broker. Un byte rate que parece pequeño en un modelo mental de un solo broker puede agregarse entre brokers cuando las particiones están distribuidas, y el trabajo ya encolado del producer sigue drenando después de quitar o cambiar la quota. Mide la forma en tu topología antes de tratar un número como cap total por tenant.

## Archivos

| Archivo | Propósito |
|---|---|
| `docker-compose.yml` | Tres nodos KRaft combinados broker/controller con listeners internos y localhost correctos, defaults RF=3 y `min.insync.replicas=2` |
| `scripts/kafka_lab.py` | Runner principal para failover de broker, semántica de durabilidad, rebalances, reasignación, quotas, failover de controller y smoke checks |
| `scripts/rebalance_member.py` | Subproceso miembro de consumer group que registra asignaciones, revocaciones, callbacks y registros consumidos para el drill de rebalance |
| `scripts/capacity_plan.py` | Cálculo worked de capacidad para retención, replicación, compresión, read fan-out y headroom operativo |
| `scripts/render_charts.py` | Genera los SVG localizados desktop/mobile desde el dataset JSON versionado |
| `scripts/security_verification.py` | Genera credenciales locales descartables, arranca el nodo de verificación SASL/ACL y registra checks positivos y negativos de autenticación/autorización |
| `security/docker-compose.yml` | Nodo KRaft combinado único usado solo para el drill local de SASL/PLAIN y StandardAuthorizer |
| `dr/docker-compose.yml` y `dr/mm2.properties` | Dos clusters KRaft de un nodo más MirrorMaker 2 dedicado para experimentos de replicación de disaster recovery |
| `scripts/run_evidence.py` | Ejecuta la pipeline completa de evidencia en orden |
| `config/server-production.properties` | Baseline anotado de producción para listeners, replicación, durabilidad, retención, quotas y controlled shutdown |
| `config/producer-tuning.py` | Smoke test ejecutable de producer con los ajustes durability-first discutidos en la guía |
| `config/consumer-tuning.py` | Smoke test ejecutable de consumer con commits manuales, grupo efímero y reset earliest |
| `scripts/create-topics.sh` | Crea topics de ejemplo con configuración explícita de particiones, replicación, retención y cleanup |
| `scripts/check-health.sh` | Snapshot de salud para endpoints de brokers, particiones sub-replicadas, ISR, controller, consumer groups y log directories |
| `tests/test_lab.py` | Tests de regresión para consistencia de evidencia cruda, análisis de failover, análisis de rebalance, cálculos de capacidad y render SVG |
| `results/` | Datasets JSON/CSV versionados, logs crudos de sondas, transcripts de drills, ejemplo de capacidad y gráficos SVG localizados |

## Ejecutar

Requisitos: Docker, Python 3.12-3.14 y suficiente memoria libre para tres contenedores Kafka. Python 3.15 todavía no tiene wheel compatible para confluent-kafka 2.12.2. La pipeline completa de evidencia reinicia contenedores muchas veces y puede tardar decenas de minutos.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

python -m pytest tests -q
python scripts/run_evidence.py
```

Para ejecutar un drill en lugar de la pipeline completa:

```bash
python scripts/kafka_lab.py smoke
python scripts/kafka_lab.py failover --failover-runs 3
python scripts/kafka_lab.py durability
python scripts/kafka_lab.py rebalance
python scripts/kafka_lab.py reassignment
python scripts/kafka_lab.py quota
python scripts/kafka_lab.py controller
python scripts/security_verification.py
python scripts/capacity_plan.py
python scripts/render_charts.py
```

Para arrancar solo la topología de replicación MirrorMaker:

```bash
docker compose -p kafka-dr-lab -f dr/docker-compose.yml up -d
```

Limpieza:

```bash
python scripts/kafka_lab.py down   # detiene contenedores
python scripts/kafka_lab.py clean  # también elimina volúmenes
docker compose -p kafka-security-lab -f security/docker-compose.yml down -v
docker compose -p kafka-dr-lab -f dr/docker-compose.yml down -v
```

## Caveats de medición

- La red de Docker Desktop y la VM Windows/Linux inflan la latencia. Compara fases dentro de cada corrida; no copies estos milisegundos a un SLO de producción.
- Los drills de broker y controller usan `docker kill`, así que prueban comportamiento ante fallo de proceso/contenedor, no ante pérdida de energía del host ni partición de red.
- La sonda de failover usa delivery timeout de 20s. Un timeout más corto puede convertir la misma ventana de elección de líder en fallos visibles de entrega; esa es una decisión de contrato del cliente, no un defecto de Kafka.
- El drill de durabilidad usa una partición RF=2 para que un follower pausado aísle la diferencia entre acknowledge del líder y acknowledge del ISR. RF=3 con `min.insync.replicas=2` es el baseline de producción más fuerte.
- La comparación de rebalance usa dos rondas por protocolo. Alcanza para mostrar la diferencia de forma de revocación, no para publicar afirmaciones de percentiles.
- Los números de reasignación dependen de tamaño de payload, cantidad de particiones, caché de disco y red de Docker. Usa la proporción entre corridas con y sin throttle, no los absolutos 2,88s o 6,71s.
- El drill de seguridad usa SASL/PLAIN sobre PLAINTEXT en localhost a propósito para probar autenticación y autorización sin maquinaria de certificados. Verifica comportamiento de mecanismo y ACLs; el transporte de producción todavía necesita TLS, gestión de secretos y normalmente un mecanismo SASL más fuerte o mTLS.
- La topología DR usa clusters source y target de un nodo para aislar la replicación MirrorMaker y la mecánica de cutover. No es evidencia de HA de brokers.
- La calculadora de capacidad es aritmética determinista, no una prueba de carga. Valídala contra tráfico real, ratio de compresión, overhead de índices y headroom para reparación.
