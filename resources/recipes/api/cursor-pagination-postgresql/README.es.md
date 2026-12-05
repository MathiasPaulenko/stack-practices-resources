# Paginación por Cursor en PostgreSQL (Keyset vs OFFSET)

Companion ejecutable de la receta de StackPractices en <https://stackpractices.com/es/recipes/cursor-pagination-postgresql/>.

Este repositorio no es solo un snippet de paginación. Incluye el benchmark y el harness de corrección usados para verificar la receta: claves de orden duplicadas, navegación hacia atrás, valores NULL, orden mixto, cursores ligados a filtros, borrados e inserts tardíos.

## Archivos

| Archivo | Lenguaje | Descripción |
|------|----------|-------------|
| `schema.sql` | SQL | Esquema, índices compuestos, índice parcial y columna generada |
| `cursor_pagination.ts` | TypeScript | Repositorio con `pg` y cursores firmados/ligados a filtros |
| `cursor_pagination.py` | Python | Implementación async con `asyncpg` |
| `CursorPagination.java` | Java | Implementación JDBC con cursores firmados con HMAC |
| `benchmark.py` | Python | Benchmark OFFSET vs keyset sobre 1,2M filas |
| `correctness_test.py` | Python | Matriz ejecutable de edge cases |
| `demo_walk.py` | Python | Recorrido visual de paginación forward/backward sobre la fixture |
| `docker-compose.yml` | Docker | Instancia de prueba PostgreSQL 17 |
| `benchmark_results.json` | JSON | Última salida medida del benchmark |
| `benchmark_plan_100k.txt` | Texto | Planes `EXPLAIN (ANALYZE,BUFFERS)` en profundidad 100k |
| `correctness_results.json` | JSON | Última salida de la matriz de corrección |

## Ejecutar la evidencia

```bash
# 1. Levanta PostgreSQL 17 en localhost:55432
docker compose up -d

# 2. Instala la dependencia Python de los scripts
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 3. Mide OFFSET vs keyset; vuelve a sembrar 1,2M filas
python benchmark.py

# 4. Ejecuta la matriz de edge cases; vuelve a sembrar una fixture de 42 filas
python correctness_test.py

# 5. Observa un recorrido de paginación forward/backward
python demo_walk.py
```

El benchmark escribe `benchmark_results.json` y `benchmark_plan_100k.txt`. El harness de corrección escribe `correctness_results.json` y sale con código distinto de cero si falla algún caso.

## Último resultado medido

Medido el 2026-12-05 con PostgreSQL 17.12 en Docker Desktop sobre Windows, 1.200.000 filas, tamaño de página 20, tres ejecuciones por query, filtrando `status = 'published' AND deleted_at IS NULL`:

| Profundidad | Mediana OFFSET | Mediana keyset | Aceleración |
|---:|---:|---:|---:|
| 0 | 0,032 ms | 0,032 ms | 1,0× |
| 10.000 | 1,168 ms | 0,023 ms | 50,8× |
| 100.000 | 12,472 ms | 0,067 ms | 186,1× |
| 1.000.000 | 139,894 ms | 0,046 ms | 3.041,2× |

Lo importante no es repetir el mismo milisegundo en otra máquina. Es la forma de la curva: OFFSET escanea cada vez más profundo en el índice; keyset empieza en el cursor y lee solo la página siguiente.

## Contrato del cursor

El payload del cursor está versionado y contiene el identificador de orden, los valores del cursor, un digest de los filtros y una expiración. El payload se codifica en base64url y se firma con HMAC. Base64 es codificación, no protección; la firma y la validación estricta son lo que hace razonable exponerlo como token opaco de API.
