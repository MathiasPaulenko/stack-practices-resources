# Generación de UUID — Ejemplos por runtime y benchmark PostgreSQL

Código de apoyo para [Generación de UUID](https://stackpractices.com/es/recipes/uuid-generation/).

El repositorio tiene dos partes:

1. Ejemplos pequeños para Python, JavaScript, Java, PostgreSQL, ULID, validación y almacenamiento binario.
2. Un benchmark reproducible de PostgreSQL que mide qué ocurre al insertar las mismas filas con claves UUIDv4 aleatorias y con claves UUIDv7 ordenadas.

## Archivos

- `uuid_generation.py` — UUIDv4, UUIDv7, fallback para Python 3.9–3.13, ULID canónico, parsing y roundtrip de 16 bytes.
- `uuid-generation.js` — UUIDv4/v7 nativo en Node cuando existe, fallback con `uuid`, ULID con `ulid`, NanoID y extracción del timestamp de UUIDv7.
- `UuidV7.java` — ejemplo con `UUID.ofEpochMillis()` de JDK 26.
- `schema.sql` — ejemplos de `uuidv7()` en PostgreSQL 18 y `gen_random_uuid()` en versiones anteriores.
- `benchmark.py` — harness del benchmark de inserción, índice y WAL en PostgreSQL.
- `benchmark_results.json` — salida medida de la ejecución publicada.
- `benchmark_console.txt` — transcripción de consola de la ejecución publicada.
- `benchmark_summary.csv` — dataset por ejecución usado para los gráficos.
- `docker-compose.yml` — instancia PostgreSQL 18 en localhost, puerto 55433.
- `requirements.txt` — dependencia Python pineada para el benchmark.
- `test_uuid_generation.py` — suite unittest de stdlib.

## Ejecutar los ejemplos pequeños

```bash
python uuid_generation.py
python -m unittest test_uuid_generation.py

npm install
node uuid-generation.js
```

`UuidV7.java` requiere JDK 26 o posterior. Los JDK anteriores no exponen UUIDv7 en `java.util.UUID`.

## Reproducir el benchmark PostgreSQL

Requiere Docker y Python 3.11+.

```bash
docker compose up -d --wait
python -m venv .venv
source .venv/bin/activate   # .venv\Scripts\activate en Windows PowerShell
pip install -r requirements.txt
python benchmark.py
```

En Git Bash de Windows, activa el entorno con `source .venv/Scripts/activate`.

La carga por defecto inserta 500.000 filas por ejecución, dos ejecuciones por tratamiento en orden v4/v7/v7/v4. Las claves se pregeneran en tablas staging unlogged antes de la fase medida, ambos tratamientos usan el tipo `uuid` de PostgreSQL y cada fila lleva el mismo payload de 96 bytes. La tabla destino se recrea en cada ejecución con el índice de la primary key ya presente, de modo que el mantenimiento del índice forma parte del insert medido.

El script registra:

- tiempo de inserción y filas/segundo
- bytes de WAL generados durante la fase medida
- tamaño de tabla e índice de la primary key
- nivel del B-tree, páginas hoja, densidad media de hojas y fragmentación según `pgstatindex`

Overrides útiles:

```bash
UUID_BENCH_ROWS=100000 UUID_BENCH_RUNS=1 python benchmark.py
UUID_BENCH_CHUNK=1000 python benchmark.py
```

El benchmark usa `synchronous_commit = off` en la sesión de prueba. Así la comparación se centra en el mantenimiento del índice y no en la latencia de flush a disco, pero también significa que las filas/segundo absolutas no son una estimación de capacidad para producción. La evidencia útil está en densidad, fragmentación, tamaño de índice y WAL.

Para parar y eliminar el volumen de prueba:

```bash
docker compose down -v
```
