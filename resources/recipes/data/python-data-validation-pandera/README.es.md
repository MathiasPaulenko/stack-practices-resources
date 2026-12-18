# Validación de DataFrames con Pandera — Lab Companion

Código companion de la receta de StackPractices [Validar schemas de DataFrame con Pandera](https://stackpractices.com/es/recipes/python-data-validation-pandera/).

Todo lo que la página muestra se genera aquí: los fixtures, el reporte de fallos, los números del benchmark y los gráficos. Si un snippet de la página se desincroniza de este repo, los tests fallan.

## Estructura

- `examples/` — scripts ejecutables, verbatim con los snippets de la página:
  - `validate_batch.py` — el contrato de schema y una primera validación en un archivo
  - `failure_report.py` — validación lazy contra el fixture con drift, leyendo `failure_cases`
  - `pipeline_gate.py` — validación de entrada/salida en los bordes del pipeline más un splitter de cuarentena
  - `polars_validation.py` — el mismo contrato sobre un frame de Polars
  - `hypothesis_check.py` — un t-test de dos muestras real con `Hypothesis`
  - `polars_lazyframe_trap.py` — demuestra que validar un LazyFrame de Polars se salta silenciosamente los checks de datos
- `scripts/` — harness del lab:
  - `make_fixtures.py` — regenera los fixtures CSV
  - `run_benchmarks.py` — mide el coste de validación (el paso lento, un par de minutos)
  - `make_charts.py` — renderiza los SVG del benchmark desde el JSON medido
  - `run_all.py` — regenera todo en orden (`--no-benchmark` para saltar el paso lento)
- `fixtures/` — `orders_valid.csv` (pasa) y `orders_drifted.csv` (drift upstream a propósito)
- `results/` — evidencia versionada: outputs de los ejemplos, `benchmark-results.json`, SVG de los gráficos
- `corpus/` — `import-styles.csv`: codificación puntual de 14 páginas de tutoriales/documentación de pandera (estilo de import, resultado en pandera 0.37, evidencia verbatim), que respalda la sección de trampas de API de la página
- `tests/` — suite pytest que ejercita cada ejemplo, el contrato del schema y las trampas de API

## Ejecución

```bash
pip install -r requirements.txt
python -m pytest tests/ -v
python scripts/run_all.py --no-benchmark   # regenera fixtures + outputs
python scripts/run_all.py                  # pasada completa incluyendo el benchmark
```

## Qué midió el benchmark

Coste de validación sobre datos válidos, mediana de 5 repeticiones cronometradas tras un warm-up, mismo lote generado para cada configuración. Medido el 2026-12-18 en Windows 11, Python 3.12.10, pandera 0.37.1, pandas 3.1.2, polars 2.2.0. Repeticiones crudas en `results/benchmark-results.json`; `measured_at` se estampa una vez y no se sobrescribe en re-corridas, para que la procedencia de los números se mantenga honesta.

Mediana de tiempo a 1M filas: checks incorporados de pandas ~24 ms, un check personalizado vectorizado ~26 ms, el mismo check escrito por elemento ~260 ms, checks incorporados de polars ~57 ms. Toma estos números como formas, no como constantes universales — los absolutos se mueven con el hardware y el ancho de los datos.
