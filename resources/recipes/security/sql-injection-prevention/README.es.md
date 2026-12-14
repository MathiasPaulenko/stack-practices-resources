# Prevención de inyección SQL — Código complementario

Harness ejecutable multi-stack para la receta [Prevención de inyección SQL con consultas parametrizadas](https://stackpractices.com/es/recipes/sql-injection-prevention/).

El laboratorio levanta PostgreSQL 16.11 en Docker, ejecuta los mismos siete casos con Python (`psycopg` y SQLAlchemy), Node.js (`pg` y Sequelize) y Java (JDBC y jOOQ), y guarda evidencia legible por máquinas además de una transcripción. Cada runner usa su propio schema y siembra las mismas filas, así que los resultados son comparables.

## Qué verifica

| Caso | Qué muestra el harness |
| --- | --- |
| `classic_injection` | Una consulta concatenada por email devuelve filas que no coinciden; la versión con binding no devuelve ninguna para el mismo payload. |
| `legitimate_apostrophe` | La concatenación rompe un email válido como `o'connor@example.com`; el binding devuelve la fila correcta. |
| `order_by_allowlist` | Una clave de orden maliciosa se rechaza antes de construir SQL. |
| `sort_direction_allowlist` | Una dirección de orden maliciosa se rechaza antes de construir SQL. |
| `like_wildcards` | Un patrón `LIKE` bindeado pero sin escape devuelve coincidencias de más; escapar `%` y `_` los trata como literales. |
| `orm_raw_escape_hatch` | Interpolar en `text()` de SQLAlchemy, una consulta cruda de Sequelize o un fragmento SQL plano de jOOQ reabre la inyección; el binding del ORM mantiene el valor como dato. |
| `second_order_injection` | Un valor insertado de forma segura puede inyectar después si otra consulta lo concatena. |

Los casos de `ORDER BY` verifican el rechazo antes de la ejecución. No ejecutan un payload destructivo.

## Ejecutar el harness

Requisitos: Docker con Compose v2 y Python 3.10+ en el host. Python solo orquesta los contenedores; la base de datos y los runners de lenguaje se ejecutan dentro de Docker.

```bash
python lab/run_harness.py
```

El script construye las imágenes, levanta un contenedor PostgreSQL desechable, ejecuta cada stack, agrega los resultados y apaga el laboratorio. Una corrida correcta termina con:

```text
PASS cross-stack harness: results/cross-stack-results.json and results/transcript.md
```

## Salidas

| Archivo | Contenido |
| --- | --- |
| `results/cross-stack-results.json` | Matriz combinada legible por máquinas para Python, Node.js y Java. |
| `results/transcript.md` | Transcripción legible de la misma corrida, con versiones de drivers y base de datos. |
| `results/python.json`, `results/node.json`, `results/java.json` | Salidas crudas por stack. |
| `results/python.txt`, `results/node.txt`, `results/java.txt` | Transcripciones cortas de consola por stack. |
| `results/postgres-protocol-log.txt` | Extracto filtrado del log de sentencias de PostgreSQL que muestra SQL concatenado junto a una ejecución por protocolo extendido con un parámetro `$1`. |
| `results/captures/sql-injection-harness-terminal.mp4` | Grabación de terminal de los tres runners y el agregador pasando. |
| `results/captures/sql-injection-harness-terminal-poster.webp` | Frame poster extraído del final de la grabación. |

## Archivos copiables

| Archivo | Qué contiene |
| --- | --- |
| `python/parameterized_queries.py` | Patrones de psycopg para valores bindeados, listas permitidas en ORDER BY y escape en LIKE. |
| `node/parameterized_queries.js` | Los mismos patrones con el driver `pg`. |
| `java/src/main/java/UserRepository.java` | Los mismos patrones con `PreparedStatement` de JDBC. |
| `python/runner.py`, `node/runner.js`, `java/src/main/java/SqlInjectionHarness.java` | Runners que siembran datos, ejecutan controles negativos y escriben la evidencia. |
| `docker-compose.yml` | PostgreSQL más los tres servicios de runners aislados. |
| `review-patterns.txt` | Patrones amplios de ripgrep para encontrar construcción de strings SQL antes de un merge. |
| `python/protocol_probe.py` | Sonda pequeña usada para capturar el contraste en el log de sentencias de PostgreSQL. |
| `lab/capture_protocol_log.py` | Reproduce y extrae la evidencia del log de protocolo. |
| `scripts/sql-injection-harness-terminal.tape` | Cinta VHS de la grabación de terminal. |
| `scripts/render_terminal_capture.py` | Construye las imágenes, graba la cinta, optimiza el MP4 y extrae el poster. |

## Regenerar las capturas de evidencia

El extracto de protocolo y el video de terminal son artefactos reproducibles, no capturas únicas:

```bash
python lab/capture_protocol_log.py
python scripts/render_terminal_capture.py
```

`capture_protocol_log.py` construye el runner de Python, ejecuta la sonda, filtra el log de PostgreSQL y apaga el laboratorio. `render_terminal_capture.py` construye todas las imágenes, graba la cinta VHS, re-codifica el MP4 con faststart y extrae el frame final del poster. VHS y ffmpeg solo hacen falta para regenerar el video.

## Ejecución manual con contenedores

```bash
docker compose build
docker compose up -d db
docker compose run --rm python-runner
docker compose run --rm node-runner
docker compose run --rm java-runner
docker compose run --rm aggregator
docker compose down --remove-orphans
```

Usa `COMPOSE_PROJECT_NAME=sqlinjectionprevention` si ejecutas los comandos fuera de `lab/run_harness.py` y quieres el mismo nombre aislado de proyecto.

## Fuente

- https://stackpractices.com/recipes/sql-injection-prevention/
- https://stackpractices.com/es/recipes/sql-injection-prevention/
