# Redis en Producción — Laboratorio medido de operación

Companion ejecutable de [Guía completa de Redis en producción](https://stackpractices.com/es/guides/complete-guide-redis-production/).

El laboratorio convierte consejos de producción en drills de fallo. Arranca contenedores reales de Redis 8.2.0, escribe datos de sonda con timestamps, mata primaries, llena memoria, hace snapshots bajo carga, restaura backups y registra lo que vio el cliente. Los números no son SLO universales; son mediciones reproducibles desde Docker Desktop en Windows, útiles para entender forma y orden de magnitud antes de repetir los drills en tu propio entorno.

Ejecución actual versionada, medida el 2026-12-22 con Docker Server 29.10.1:

| Drill | Resultado |
|---|---|
| Persistencia ante crash | Sin persistencia se perdieron 100/100 escrituras de sonda. RDB perdió exactamente las 50 escrituras posteriores a su snapshot de mitad de corrida en 3/3 ejecuciones. AOF y RDB+AOF recuperaron 100/100 tras `docker kill`. |
| Failover de Sentinel | Outage medio de escritura visible por el cliente: 2,37s con `down-after` 1s, 6,05s con 5s y 10,91s con 10s. Una de las nueve corridas produjo una escritura ambigua. Un cliente de control con primary hardcodeado falló todas las escrituras posteriores. |
| Presión de eviction | Con `maxmemory` de 12mb y 12.000 escrituras intentadas de 1KB, `allkeys-lru` evictó 3.132 keys incluida la canary; `allkeys-lfu` evictó 3.150 pero conservó la canary caliente; `noeviction` aceptó 8.873 escrituras y después devolvió `OOM command not allowed`. |
| BGSAVE bajo escrituras | El fork subió de 4,394ms con 256MB de payload a 9,933ms con 768MB. La latencia máxima de una escritura individual durante el snapshot fue 4,984ms y 10,887ms respectivamente. |
| Memoria por serialización | Para el objeto mediano, JSON costó 255,53 bytes/objeto, MessagePack 207,55 y Redis hash 255,68 en contenedores limpios. |
| Drill de restore | Un `dump.rdb` copiado a un contenedor limpio restauró 1.000/1.000 keys con el mismo checksum SHA-256 del dataset. |
| Fallo de slot en Cluster | En un cluster de 3 masters/3 réplicas, la réplica fue promovida 4,64s después de matar a su master y el slot aceptó escrituras. Al matar también la réplica promovida, el cluster quedó en `fail`; la misma escritura devolvió `CLUSTERDOWN The cluster is down`. |

El resultado de AOF necesita el mismo caveat de la guía: este drill mata el proceso Redis, no el kernel del host. Cuando Redis ya escribió el comando en el sistema operativo, un crash solo de proceso puede ser más benigno que el peor caso de un segundo de `appendfsync everysec`. Ese peor caso sigue importando ante corte de energía, muerte de la VM o fallo del kernel.

## Archivos

| Archivo | Propósito |
|---|---|
| `docker-compose.yml` | Topología Sentinel: un primary, dos réplicas, tres Sentinels y un contenedor de sonda dentro de la red |
| `scripts/redis_lab.py` | Runner principal para persistencia ante crash, failover Sentinel, serialización en memoria, latencia BGSAVE, presión de eviction y verificación de restore |
| `scripts/sentinel_probe.py` | Sonda RESP sin dependencias que clasifica escrituras Sentinel-aware y de cliente hardcodeado como `ok`, `rejected` o `ambiguous` |
| `scripts/cluster_drill.py` | Construye un Redis Cluster de seis nodos, mata un master, verifica la promoción, mata después la réplica promovida y registra la disponibilidad del slot |
| `scripts/capacity_plan.py` | Cálculo de capacidad worked derivado de los bytes/objeto medidos |
| `scripts/render_charts.py` | Genera los SVG localizados desktop/mobile desde el dataset JSON versionado |
| `scripts/run_evidence.py` | Ejecuta la pipeline completa de evidencia en orden |
| `redis-prod.conf` | Plantilla base de producción con notas de seguridad ACL-first, persistencia, seguridad de replicación, memoria y lazyfree |
| `sentinel.conf` | Plantilla Sentinel para un despliegue de quorum con tres procesos |
| `monitor.sh` | Snapshot de salud: memoria, presión, replicación, comandos lentos, `LATENCY DOCTOR` y `MEMORY DOCTOR` |
| `backup.sh` | Patrón de BGSAVE/copia/archivo desde réplica con checksum; usa `aws s3 cp` solo en el paso opcional de archivo en S3 |
| `tests/test_lab.py` | Tests de regresión para encoding RESP, análisis de failover, consistencia de evidencia cruda, formas de objeto, parsing de Cluster y render SVG |
| `results/` | Datasets JSON/CSV versionados, logs crudos de failover y supervivencia por escritura, transcripts de drills, ejemplo de capacidad y gráficos SVG, incluidos la línea temporal de failover del cliente y la matriz de supervivencia de persistencia |

## Ejecutar

Requisitos: Docker, Python 3.13+ y suficiente memoria libre para el brazo BGSAVE de 768MB.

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
python scripts/redis_lab.py persistence --persistence-runs 3
python scripts/redis_lab.py failover --failover-runs 3
python scripts/redis_lab.py memory
python scripts/redis_lab.py bgsave
python scripts/redis_lab.py eviction
python scripts/redis_lab.py restore
python scripts/cluster_drill.py
python scripts/capacity_plan.py
python scripts/render_charts.py
```

`redis_lab.py all` ejecuta los seis drills principales, pero deja el drill más lento de Cluster en `cluster_drill.py`. `run_evidence.py` ejecuta ambos y después reconstruye el ejemplo de capacidad y los gráficos.

## Caveats de medición

- La red de Docker Desktop y la VM Windows/Linux inflan la latencia. Compara fases dentro de cada corrida; no copies estos milisegundos a un SLO de producción.
- El drill de persistencia usa `docker kill`, así que prueba comportamiento ante crash de proceso, no ante pérdida de energía del host.
- El brazo RDB hace snapshot sincrónico después de la escritura 50. Los supervivientes esperados son las escrituras 0–49; esa es la naturaleza point-in-time de RDB hecha visible.
- Los números de memoria vienen de contenedores limpios y 1.500 objetos por brazo. Incluyen overhead de keys de Redis y comportamiento del allocator, por eso sirven para capacity planning pero no son un benchmark puro de formatos de serialización.
- El headroom copy-on-write de `capacity_plan.py` es un peor caso conservador igual al tamaño del dataset. El CoW real depende de cuánta memoria se ensucie mientras corre el snapshot hijo.
- Los drills de Sentinel y Cluster esperan la sincronización inicial de réplicas antes de matar el master porque una réplica que no está al día no es un objetivo válido de failover. En el drill de Sentinel, además, cada Sentinel debe reportar dos réplicas sincronizadas con enlaces sanos; el líder del failover se elige dentro del conjunto de Sentinels, así que comprobar un solo observador es frágil. El tiempo de failover de Redis Cluster también depende de `cluster-node-timeout`, frescura de replicación y `cluster-replica-validity-factor`.
