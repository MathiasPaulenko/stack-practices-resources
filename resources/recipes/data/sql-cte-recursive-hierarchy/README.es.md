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

- `results/benchmark.json` — mediciones con y sin índice en PostgreSQL 16 para tablas de 1k, 10k y 100k filas. Cada tiempo es la mediana de `Execution Time` en siete ejecuciones de `EXPLAIN (ANALYZE)` después de dos warmups.
- `results/engine-matrix.json` — soporte por dialecto, separando lo ejecutado de lo solo documentado.
- `results/sql-cte-index-benchmark*.svg` — gráficos desktop y mobile en inglés y español.

El benchmark compara contenedores locales. Sirve para entender la forma del problema, no como un SLA de producción.

## Archivos

| Ruta | Descripción |
| --- | --- |
| `setup_test_data.sql` | Fixture lógico portable con tipos simples `INT`, `VARCHAR` y `DECIMAL` |
| `queries/` | Archivos SQL canónicos ejecutados por el harness |
| `run_harness.py` | Harness de corrección multi-engine con salidas esperadas |
| `run_benchmark.py` | Benchmark de PostgreSQL con y sin índice |
| `generate_engine_matrix.py` | Construye `results/engine-matrix.json` |
| `generate_visuals.py` | Genera los gráficos SVG del benchmark |
| `docker-compose.yml` | Contenedores de prueba PostgreSQL 16, MySQL 8.4 y SQL Server 2022 |
| `requirements.txt` | Drivers Python de bases de datos |
| `01_*.sql` a `13_*.sql` | Ejemplos interactivos para explorar; la fuente validada está en `queries/` |

Snowflake aparece en la matriz como `docs-only`: su sintaxis recursive `WITH` y `CONNECT BY` está documentada, pero este harness no afirma haberla ejecutado.

## Licencia

MIT — consulta el repositorio principal para más detalles.
