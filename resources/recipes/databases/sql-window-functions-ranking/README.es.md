# Funciones de ventana SQL para ranking y totales acumulados

Laboratorio SQL reproducible de la receta de StackPractices
[Funciones de ventana SQL para ranking y totales acumulados](https://stackpractices.com/es/recipes/sql-window-functions-ranking/).

El laboratorio verifica las nueve consultas semánticas contra PostgreSQL 16.16, MySQL 8.4.13 y SQLite 3.53.4. También registra dos experimentos de rendimiento en PostgreSQL: una consulta selectiva de top-10 sobre 100.000 filas generadas antes y después de un índice compuesto, y un benchmark de escalado que repite la medición a cuatro tamaños de tabla.

## Estructura

| Ruta | Propósito |
| --- | --- |
| `queries/` | Diez artefactos SQL copiados verbatim en la receta |
| `sql/postgres/` | Carga de la fixture en PostgreSQL |
| `sql/mysql/` | Carga de la fixture en MySQL |
| `sql/sqlite/` | Carga de la fixture en SQLite |
| `expected/` | Filas esperadas de las nueve consultas semánticas |
| `harness/run_lab.py` | Runner Docker/sqlite, assertions, pruebas de dialecto y rendimiento |
| `harness/run_scaling.py` | Benchmark de escalado: la misma consulta medida a 10k/100k/500k/1M filas, en ambas variantes |
| `harness/generate_visuals.py` | Regenera los SVG de la receta (cobertura de frames, línea temporal de LAG, gráfico de escalado) desde los datos del fixture y `results/scaling/scaling.json` |
| `results/` | Salidas crudas, CSV canónicos, matriz de dialecto, manifiesto y receipts de `EXPLAIN` |

## Ejecutarlo

Requisitos: Docker y Python 3.11+ usando solo la biblioteca estándar. El harness levanta contenedores desechables por sí mismo.

```bash
python harness/run_lab.py
```

Una corrida correcta termina con un mensaje como este:

```text
verified 9 queries across postgres, mysql and sqlite
performance median ms: no-index=6.818, indexed=0.127
```

Los tiempos exactos varían según la máquina. Los receipts versionados son la corrida usada por la receta: `results/run-manifest.json` y `results/performance/summary.json`.

## Qué se verifica

- `ROW_NUMBER`, `RANK` y `DENSE_RANK` sobre empates deliberados.
- Consultas top-N de exactamente N filas frente a niveles con empates.
- Comportamiento de pares con `RANGE` por defecto frente a frames `ROWS` explícitos.
- Promedio móvil sobre filas, con fechas duplicadas en la entrada.
- `LAG(revenue, 12)` en una serie mensual incompleta y el mismo cálculo sobre una tabla calendario.
- `LAST_VALUE` con el frame por defecto frente a un frame completo.
- Ordenamiento explícito y portable de NULL.
- Pruebas de `NULLS LAST`, cláusulas `WINDOW` nombradas y orden descendente de NULL por defecto.
- `EXPLAIN (ANALYZE, BUFFERS)` en PostgreSQL para la consulta selectiva top-10, cinco corridas con y sin índice compuesto.
- Benchmark de escalado (`python harness/run_scaling.py`): mediana de 5 corridas tras 2 calentamientos a 10k, 100k, 500k y 1M filas por variante; receipts en `results/scaling/`.

El harness falla si la salida de algún motor difiere de los JSON en `expected/`.
