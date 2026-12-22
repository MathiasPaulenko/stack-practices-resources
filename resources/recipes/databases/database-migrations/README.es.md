# Herramientas de migración de bases de datos — laboratorio companion

Companion medido de la receta [Herramientas de migración de bases de datos](https://stackpractices.com/es/recipes/database-migrations/).

El laboratorio compara Flyway 13.14.0, Alembic 1.14.0, Liquibase 5.0.5 y Sequelize 6.37.5 contra PostgreSQL 16.6. Todo corre en contenedores desechables de Docker Compose; el directorio de datos de PostgreSQL usa tmpfs y el esquema se reinicia entre escenarios.

## Ejecutar el laboratorio

Requisitos: Docker con Docker Compose y Python 3.10+ en el host. El script del host solo usa la biblioteca estándar.

```bash
docker compose up -d --wait postgres
python harness/run_lab.py
docker compose down -v
```

`run_lab.py` copia los ejemplos canónicos en `.work/`, muta esa copia desechable para cada prueba, ejecuta los runners en Docker y escribe los artefactos medidos en `results/` y `assets/`. Los escenarios de carrera ejecutan `pg_sleep(4)` a propósito, así que una corrida completa tarda varios minutos.

No apuntes el compose a una base de datos que te importe. El harness borra el esquema `public` y ejecuta migraciones que fallan intencionadamente.

## Qué se mide

| Escenario | Patrón de recibo |
| --- | --- |
| Aplicación limpia del mismo cambio de esquema en dos pasos | `results/receipts/clean-*.txt` |
| Edición de una migración ya aplicada | `results/receipts/checksum-*.txt` |
| Atomicidad cuando falla la segunda sentencia | `results/receipts/atomic-*.txt` |
| `CREATE INDEX CONCURRENTLY` dentro o fuera de transacciones del runner | `results/receipts/concurrent-index-*.txt` |
| Adopción del runner en una base preexistente | `results/receipts/adopt-*.txt` |
| Comportamiento nativo de rollback / downgrade / undo | `results/receipts/rollback-*.txt` |
| Semántica de objetivos de rollback en Liquibase: label vs tag | `results/receipts/liquibase-label-not-tag.txt` |
| SQL autogenerado por Alembic ante un rename de columna | `results/receipts/alembic-autogenerate-rename.txt` |
| Dos runners de migración desplegando concurrentemente | `results/receipts/race-*.txt` |

Las salidas condensadas son:

- `results/matrix.json` / `results/matrix.csv` — matriz de comportamiento legible por máquina.
- `results/race-events.csv` — eventos medidos de arranque y salida para la línea temporal de despliegue concurrente.
- `results/liquibase-bootstrap-race.csv` — cinco pruebas sincronizadas de arranque frío para la inicialización de metadata de Liquibase.
- `results/alembic-autogenerate-rename.py` — migración exacta emitida por Alembic autogenerate en la corrida medida.
- `assets/migration-runner-matrix*.svg` — versiones localizadas desktop/móvil de la matriz.
- `assets/migration-race-timeline*.svg` — versiones localizadas desktop/móvil de los intervalos medidos de runners concurrentes.

El timing de las carreras es intencionadamente no determinista. Otras corridas pueden producir duraciones distintas y otro conteo de colisiones de bootstrap en Liquibase; trata esos valores como mediciones de la corrida registrada, no como probabilidades fijas. La evidencia durable es la distinción categórica: quién espera un lock, quién ejecuta el cuerpo de la migración dos veces y quién falla al escribir metadata.

## Ejemplos canónicos

`examples/` contiene la migración de dos pasos sin modificar usada como input para cada runner:

- Migraciones SQL de Flyway
- Revisiones Python de Alembic
- Changelog XML de Liquibase
- Migraciones JavaScript de Sequelize

Los ejemplos inline de la página se copian desde estos archivos. El harness nunca edita `examples/`; las pruebas solo mutan `.work/`.

## Archivos

| Ruta | Propósito |
| --- | --- |
| `docker-compose.yml` | PostgreSQL 16.6 y los cuatro servicios de migración |
| `examples/` | Migraciones canónicas para cada runner |
| `harness/run_lab.py` | Ejecuta todos los escenarios y escribe recibos, CSV/JSON y SVG |
| `harness/render_matrix_svg.py` | Renderiza la matriz medida en inglés y español |
| `harness/render_race_timeline.py` | Renderiza la línea temporal medida en inglés y español |
| `runners/` | Dockerfiles y versiones pineadas de Alembic, Liquibase y Sequelize |
| `results/` | Salidas medidas versionadas que cita la receta |
| `assets/` | Visualizaciones SVG generadas desde `results/` |
