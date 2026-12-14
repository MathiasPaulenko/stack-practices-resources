# Companion de soft deletes

Companion ejecutable de la receta de borrado lógico. Verifica qué SQL emiten SQLAlchemy, Sequelize y Hibernate sobre PostgreSQL, cómo se comportan los constraints únicos en PostgreSQL, MySQL y SQLite, y qué pasa al restaurar y purgar filas reales.

## Ejecutar el lab verificado

```bash
python verify_soft_deletes.py
```

El script reinicia solo los servicios desechables de Docker Compose en este directorio, construye los tres harness de ORM, ejecuta los experimentos, genera las tablas de evidencia y valida los outputs esperados. Usa `--keep-up` si quieres inspeccionar las bases de datos después.

La evidencia generada queda en `results/`. Estos son los archivos más útiles:

- `orm-comparison.md` — matriz de comportamiento de los tres ORM.
- `orm-sql-excerpts.md` — SQL representativo capturado en cada harness.
- `unique-constraints.md` — matriz de constraints por motor.
- `restore-output.txt` — salida del restore en cascada y del conflicto.
- `purge-output.txt` — salida del purge por lotes.

## Capturas de terminal

`results/captures/` contiene los vídeos de terminal embebidos en la página de la receta. Están programados, no grabados a mano: cada uno sale de un tape de vhs en `scripts/` que ejecuta los comandos reales del lab. Regenerarlos con los servicios de compose levantados:

```bash
vhs scripts/unique-constraints-live.tape
vhs scripts/restore-purge-live.tape
```

Las capturas son corridas de regeneración: los mensajes de error de constraints son deterministas, pero los timestamps y el id del evento de restauración se generan por corrida y diferirán de las salidas canónicas en `results/`. Restaura esos archivos con `git checkout -- results/` tras recapturar si solo querías los vídeos.

## Archivos principales

| Ruta | Descripción |
|------|-------------|
| `python/soft_delete_sqlalchemy.py` | Harness de SQLAlchemy 2.x con `with_loader_criteria` y escape hatch para incluir borrados |
| `javascript/soft_delete_sequelize.js` | Harness de Sequelize paranoid con `paranoid: false` y force-delete |
| `java/src/main/java/com/stackpractices/softdeletes/` | Harness de Hibernate `@SoftDelete` con entidades User/Post y captura de SQL |
| `python/purge_job.py` | Purge por lotes de tombstones usado en la prueba de restore/purge |
| `experiments/unique_constraints.py` | Experimento de constraints únicos en PostgreSQL/MySQL/SQLite |
| `experiments/restore_purge.py` | Pruebas de conflicto de restore, restore de árbol y purge por lotes |
| `render_evidence.py` | Genera `results/orm-comparison.*` y los excerpts de SQL desde los JSON crudos |
| `verify_soft_deletes.py` | Verificación end-to-end de la reproducibilidad del lab |
| `sql/schema_postgres.sql` | Schema de PostgreSQL con índices únicos parciales |
| `sql/schema_mysql.sql` | Schema de MySQL con clave activa generada |
| `sql/restore_functions.sql` | Helpers de restore usados por las pruebas |
| `scripts/*.tape` | Tapes de vhs que regeneran las capturas de terminal en `results/captures/` |
| `results/` | Outputs de la última ejecución verificada |

Los archivos de ORM son harness ejecutables, no fragmentos escritos solo para verse bien en el artículo. La parte copiable de cada implementación está al inicio del archivo; las assertions y la captura de SQL son lo que hace reproducible la evidencia.
