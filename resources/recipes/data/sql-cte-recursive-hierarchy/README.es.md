# CTEs recursivas para consultas jerárquicas — Recursos complementarios

Código complementario de [CTEs recursivas para consultas de datos jerárquicos](https://stackpractices.com/es/recipes/sql-cte-recursive-hierarchy/).

Este repositorio es un pequeño laboratorio de verificación, no solo una colección de snippets SQL. Las mismas filas lógicas se cargan en PostgreSQL, MySQL, SQLite y SQL Server; después `run_harness.py` compara salidas exactas para recorridos de árbol, organigramas, agregaciones, rollups, explosión de BOM, ordenación y detección de ciclos.

## Inicio rápido

Requisitos: Docker con Compose, Python 3.10+ y pip.

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

docker compose up -d --wait
python run_harness.py
```

Línea final esperada:

```text
recursive CTE harness: 43/43 checks passed
```

El harness escribe `results/harness-results.json` con versiones de los engines, el comando, la metodología y todas las filas reales comparadas.

## Benchmark

```bash
python run_benchmark.py
python generate_visuals.py
python generate_engine_matrix.py
```

Esto produce:

- `results/benchmark.json` — mediciones con y sin índice en PostgreSQL 16 para tablas de 1k, 10k y 100k filas. Cada tiempo es la mediana de `Execution Time` en siete ejecuciones de `EXPLAIN (ANALYZE)` después de dos warmups, y cada medición incrusta el plan de query completo que la produjo.
- `results/engine-matrix.json` — soporte por dialecto, separando lo ejecutado de lo solo documentado.
- `results/sql-cte-index-benchmark*.svg` — gráficos desktop y mobile en inglés y español.

El benchmark compara contenedores locales. Sirve para entender la forma del problema, no como un SLA de producción.

## Experimento de recursión desbocada

```bash
python run_runaway.py
```

Carga el fixture cíclico sucio (1 -> 12 -> 3 -> 2 -> 1) en cada engine y ejecuta el recorrido sin predicado de profundidad y sin guarda de ciclos. Escribe `results/runaway.json` con lo que cada engine hace realmente: MySQL y SQL Server abortan por sus caps de recursión en milisegundos, PostgreSQL solo se detiene por `statement_timeout` y SQLite no tiene freno alguno del lado del engine. Los tiempos son de una corrida única; los resultados y los textos de error verbatim son los hechos duraderos.

## Diagrama del BOM

```bash
python generate_bom_diagram.py
```

Genera `sql-cte-bom-dag.d2` / `sql-cte-bom-dag.es.d2` desde `BOM_ROWS` en `run_harness.py` y los renderiza con el CLI de d2 a `results/sql-cte-bom-dag*.svg`. Las flechas convergentes en PART-X son la razón estructural de que la agregación tenga que ocurrir después de la explosión. Requiere el binario de d2 en PATH o en la ubicación de instalación por defecto de Windows.

## Archivos

| Ruta | Descripción |
| --- | --- |
| `setup_test_data.sql` | Fixture lógico portable con tipos simples `INT`, `VARCHAR` y `DECIMAL` |
| `queries/` | Archivos SQL canónicos ejecutados por el harness |
| `run_harness.py` | Harness de corrección multi-engine con salidas esperadas |
| `run_benchmark.py` | Benchmark de PostgreSQL con y sin índice, con planes capturados |
| `run_runaway.py` | Experimento de recursión sin guarda en los cuatro engines |
| `generate_bom_diagram.py` | Genera las fuentes del diagrama DAG del BOM y las renderiza con d2 |
| `generate_engine_matrix.py` | Construye `results/engine-matrix.json` |
| `generate_visuals.py` | Genera los gráficos SVG del benchmark |
| `docker-compose.yml` | Contenedores de prueba PostgreSQL 16, MySQL 8.4 y SQL Server 2022 |
| `requirements.txt` | Drivers Python de bases de datos |
| `01_*.sql` a `13_*.sql` | Ejemplos interactivos para explorar; la fuente validada está en `queries/` |

Snowflake aparece en la matriz como `docs-only`: su sintaxis recursive `WITH` y `CONNECT BY` está documentada, pero este harness no afirma haberla ejecutado.

## Licencia

MIT — consulta el repositorio principal para más detalles.
