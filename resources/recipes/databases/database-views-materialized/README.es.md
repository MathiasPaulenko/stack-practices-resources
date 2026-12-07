# Laboratorio de vistas y vistas materializadas

Código complementario de la receta de StackPractices sobre vistas y vistas materializadas.

Es un laboratorio Docker reproducible, no una colección de fragmentos de sintaxis. Carga el mismo reporte lógico en PostgreSQL, SQL Server y MySQL, y mide qué cambia cuando ese reporte es una vista normal, una materialized view de PostgreSQL, una indexed view de SQL Server o una summary table de MySQL.

## Qué cubre

- **PostgreSQL 16.16**: vista normal, materialized view, refresh bloqueante vs concurrente, `WITH NO DATA`, requisitos inválidos de índice único, staleness, tamaño de objetos y tabla de log de refreshes.
- **SQL Server 2022 Developer Edition**: vista normal, indexed view con `SCHEMABINDING`, el error real de `COUNT_BIG(*)`, tiempo de lectura con `NOEXPAND` y costo de escritura antes/después de crear la indexed view.
- **MySQL 8.4**: vista normal, summary table, rebuild con swap atómico usando `RENAME TABLE`, comportamiento de lectores durante el swap, staleness y amplificación de escritura con triggers para un agregado aditivo más simple.

La receta menciona MariaDB porque operativamente tiene la misma forma —no hay materialized views nativas—, pero el contenedor medido es MySQL 8.4.

## Requisitos

- Docker con Docker Compose
- Python 3.12+
- Paquetes de `requirements.txt`

```bash
python -m pip install -r requirements.txt
```

SQL Server necesita memoria suficiente para el contenedor oficial. El laboratorio completo levanta tres bases de datos a la vez.

## Ejecutarlo

```bash
bash scripts/run-lab.sh
```

El script recrea los contenedores, ejecuta los tres experimentos, regenera el dataset de evidencia y los SVG, y elimina el proyecto Docker Compose al salir. En Git Bash de Windows usa `py -3.12` automáticamente si está disponible; si no, usa `python3`. Podés overridearlo con `PYTHON_BIN`.

Para regenerar los archivos derivados sin volver a levantar las bases y comprobar sus campos de evidencia obligatorios:

```bash
python scripts/build-evidence.py
python scripts/test-build-evidence.py
```

## Archivos importantes

- `results/postgres-results.json` — timings medidos de PostgreSQL, muestras de lectores durante refresh, tamaños, filas de staleness y errores de requisitos.
- `results/postgres-errors.txt` — errores exactos de PostgreSQL para índice único faltante/parcial/expresión y para una materialized view no poblada.
- `results/mysql-results.json` — timings de MySQL para vista/summary table, muestras de lectores durante el swap atómico y costo de escritura con triggers.
- `results/sqlserver-results.json` — timings de SQL Server, ratio de escritura, edición y el error capturado de `COUNT_BIG(*)`.
- `results/evidence-matrix.json` — dataset normalizado usado por el artículo.
- `results/evidence-matrix.md` — matriz operativa en Markdown.
- `results/dbviews-read-cost*.svg` — costo de lectura de vista normal vs materialized/indexed/summary, desktop/mobile y EN/ES.
- `results/dbviews-refresh-timeline*.svg` — visualización de refresh bloqueante vs concurrente en PostgreSQL, desktop/mobile y EN/ES.
- `results/dbviews-mysql-swap-timeline*.svg` — latencia de lectores durante el rebuild+swap atómico de MySQL, desktop/mobile y EN/ES.
- `results/dbviews-write-cost*.svg` — ratios de costo en el write path y tiempos absolutos de batch, desktop/mobile y EN/ES.
- `results/dbviews-storage-compression*.svg` — storage de tablas base PostgreSQL vs agregado materializado, desktop/mobile y EN/ES.
- `results/dbviews-operational-matrix*.svg` — matriz operativa comparativa, desktop/mobile y EN/ES.

## Resultados medidos que conviene leer dos veces

No son benchmarks universales. Son evidencia reproducible de contenedores Docker locales, medidos el 2026-12-07 con 500.000 orders y 1.000.000 order items.

- Vista normal PostgreSQL: **842ms**; lectura de materialized view: **1,23ms**.
- Refresh bloqueante PostgreSQL: **741ms**, con una lectura concurrente esperando **737ms**. Refresh concurrente: **690ms**, con latencia máxima de lectura de **1,5ms** y sin errores.
- Vista normal SQL Server: **145ms**; lectura de indexed view con `NOEXPAND`: **1,66ms**. El batch de 5.000 orders/10.000 items fue **1,44x** más lento después de crear la indexed view.
- Vista normal MySQL: **1.506ms**; lectura de summary table: **1,35ms**. Rebuild más swap atómico llevó **1.211ms**; los lectores no tuvieron errores, aunque la ventana de metadata lock llevó la lectura máxima a **51ms**.
- El mantenimiento con triggers de un agregado aditivo más simple hizo el batch de 5.000 inserts **2,15x** más lento.

## Mapa de archivos

- `docker-compose.yml` — contenedores PostgreSQL 16, MySQL 8.4 y SQL Server 2022.
- `experiments/postgres_lab.py` — harness de medición PostgreSQL.
- `experiments/mysql_lab.py` — harness de medición MySQL.
- `experiments/sqlserver_lab.py` — harness de medición SQL Server.
- `scripts/run-lab.sh` — runner completo.
- `scripts/build-evidence.py` — dataset normalizado y generador de SVG.
- `scripts/test-build-evidence.py` — checks de regresión para los archivos de evidencia generados.
- `postgresql_views.sql`, `sqlserver_indexed_view.sql`, `mysql_simulated_mv.sql`, `pg_cron_schedule.sql` — extractos SQL cortos para lectores que solo necesitan un motor. La evidencia medida viene de `experiments/` y `results/`.
