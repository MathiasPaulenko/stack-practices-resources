# Connection Pooling para bases de datos y clientes HTTP

Laboratorio de evidencia companion de la receta de StackPractices:
https://stackpractices.com/es/recipes/connection-pooling/

Este repositorio no es una colección de snippets aislados. Es un laboratorio reproducible con Docker que compara conexiones directas con conexiones reutilizadas desde un pool en PostgreSQL, MySQL, Redis y un servicio HTTP local.

## Qué mide el laboratorio

- una conexión por operación frente a checkout/reutilización desde un pool;
- identificadores distintos de conexión observados en el backend durante cada corrida;
- latencia media y p95, throughput y errores de operación;
- comportamiento ante agotamiento del pool en `psycopg_pool`, mysql-connector-python, redis-py, node-postgres, ioredis, urllib3 y undici;
- la diferencia entre urllib3 con `pool_block=True` y el modo no acotado `pool_block=False`.

Los resultados son mediciones locales en contenedores. Sirven para ver la estructura del costo, pero no son benchmarks universales para bases de datos en la nube ni redes de producción.

## Requisitos

- Docker con Docker Compose
- Python 3.12+ solo si quieres ejecutar los clientes Python desde el host
- Node.js 22+ solo si quieres instalar y ejecutar los clientes Node desde el host

La ruta principal construye imágenes de cliente para Python y Node, así que la instalación local de ambos lenguajes es opcional.

## Ejecutar todo el laboratorio

```bash
docker compose up -d --wait
python scripts/run_lab.py --operations 240 --concurrency 12 --keep-up
```

`run_lab.py` hace un arranque limpio con Compose, construye las imágenes de cliente, ejecuta 16 mediciones directas/pooled, corre las demos de agotamiento y regenera los archivos de evidencia en `results/`.

Usa `--skip-node` para una corrida solo de Python. Omite `--keep-up` para eliminar los servicios y volúmenes de Compose al terminar.

## Ejecutar una medición manual

```bash
docker build -f Dockerfile.python -t connection-pooling-python-client .
docker run --rm --network connection-pooling-lab \
  -v "$PWD/results:/app/results" \
  -e PGHOST=postgres -e PGPORT=5432 \
  -e MYSQL_HOST=mysql -e MYSQL_PORT=3306 \
  -e REDIS_HOST=redis -e REDIS_PORT=6379 \
  -e HTTP_BASE_URL=http://http-target:8000 \
  connection-pooling-python-client \
  python/bench_pool.py --resource postgres --mode pooled --operations 240 --concurrency 12
```

Comando equivalente en Node:

```bash
docker build -f Dockerfile.node -t connection-pooling-node-client .
docker run --rm --network connection-pooling-lab \
  -v "$PWD/results:/app/results" \
  -e PGHOST=postgres -e PGPORT=5432 \
  -e MYSQL_HOST=mysql -e MYSQL_PORT=3306 \
  -e REDIS_HOST=redis -e REDIS_PORT=6379 \
  -e HTTP_BASE_URL=http://http-target:8000 \
  connection-pooling-node-client \
  src/bench_pool.js --resource postgres --mode pooled --operations 240 --concurrency 12
```

Los recursos disponibles son `postgres`, `mysql`, `redis` y `http`; los modos son `direct` y `pooled`.

## Validación de Java

El ejemplo de Java usa HikariCP para PostgreSQL y OkHttp para HTTP. Se compila con Maven dentro de Docker, así que no hace falta un JDK local:

```bash
MSYS_NO_PATHCONV=1 docker run --rm -v "$PWD/java:/workspace" -w /workspace \
  maven:3.9.11-eclipse-temurin-21 \
  mvn -q -DskipTests package
```

El prefijo `MSYS_NO_PATHCONV=1` no molesta en Linux/macOS y evita que Git Bash en Windows reescriba rutas Unix del contenedor.

La salida de compilación queda en `results/java-build.txt` cuando se ejecuta con el comando de mantenimiento usado en este laboratorio.

## Evidencia de ejecución Java

El ejemplo también corre contra la red Compose en vivo. Satura el pool HikariCP (maximumPoolSize=4, 8 tareas concurrentes, `pg_sleep(1s)`) e imprime snapshots reales de `HikariPoolMXBean` mientras los threads esperan:

```bash
python scripts/run_java_example.py
```

La salida queda en `results/java-run.txt` y se renderiza en `results/pooling-java-run*.svg`. Las dependencias Maven se cachean en el volumen Docker `connection-pooling-m2` para que las corridas siguientes sean rápidas.

## Archivos de evidencia

| Archivo | Contenido |
| ------- | --------- |
| `results/benchmark-results.jsonl` | Filas crudas de mediciones en formato machine-readable |
| `results/evidence-summary.json` | Dataset normalizado con entorno, metodología, mediciones y comparaciones |
| `results/evidence-summary.md` | Tabla de mediciones legible |
| `results/python-exhaustion.txt` / `.json` | Experimentos de agotamiento de pools y `pool_block` en Python |
| `results/node-exhaustion.txt` / `.json` | Experimentos de agotamiento y cliente compartido en Node |
| `results/pooling-measured-impact*.svg` | Gráficos desktop/mobile derivados de datos, en inglés y español |
| `results/pooling-terminal-output*.svg` | Capturas estilo terminal generadas desde la salida del laboratorio |
| `results/pooling-connection-churn*.svg` | Serie temporal de `pg_stat_activity` server-side durante corridas directas vs pooled de PostgreSQL |
| `results/pooling-http-waterfall*.svg` | Waterfall por request de seis requests lentas a través de un pool urllib3 de tamaño dos, `pool_block` true vs false |
| `results/pooling-java-run*.svg` | Captura estilo terminal de la corrida real de saturación HikariCP |
| `results/java-run.txt` | Salida real del ejemplo HikariCP/OkHttp corriendo contra la red Compose |
| `results/java-build.txt` | Log de validación con Maven dockerizado |

## Estructura del repositorio

```text
docker-compose.yml       PostgreSQL, MySQL, Redis y servicio HTTP con threads
init/                    Esquemas de base de datos y filas semilla
python/                  Clientes Python de benchmark y agotamiento
node/                    Clientes Node de benchmark y agotamiento
java/                    Ejemplo HikariCP + OkHttp validado por compilación
scripts/run_lab.py       Runner reproducible del laboratorio completo
scripts/build-evidence.py Generador de dataset y SVG
scripts/test-evidence.py  Checks de regresión para la evidencia generada
http_server.py           Servicio HTTP con threads que expone IDs de conexión
```

## Verificar la evidencia

```bash
python scripts/test-evidence.py
```

El check verifica que existan todos los assets requeridos, que estén las ocho comparaciones cliente/recurso y que las corridas pooled hayan usado menos conexiones distintas del backend que las corridas directas.
