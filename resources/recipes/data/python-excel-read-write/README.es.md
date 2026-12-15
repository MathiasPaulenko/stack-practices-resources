# Laboratorio de workbooks Excel en Python — comportamiento verificado y medido

Laboratorio complementario de la recipe de StackPractices [Leer y escribir archivos Excel en Python](https://stackpractices.com/es/recipes/python-excel-read-write/). Los ejemplos inline de la página salen de estos scripts, y cada afirmación de comportamiento tiene un archivo de respaldo en `results/`.

## Qué verifica

- Los snippets de quickstart, selección de hojas, reporte formateado, append y streaming se ejecutan tal como aparecen en la página.
- Qué pasa con las celdas de fórmula antes y después de que el workbook tenga resultados cacheados.
- Qué sobrevive cuando pandas u openpyxl agregan una hoja a un workbook formateado.
- Cómo sobreviven los tipos de celda comunes al round-trip por openpyxl, pandas/openpyxl y pandas/calamine.
- Tipos y mensajes reales de excepción para engines faltantes, archivos `.xls`, hojas desconocidas, colisiones de append y zips corruptos.
- Cuándo `=1+1` se guarda como fórmula y cuándo queda como texto.
- Tiempo local de lectura/escritura y RSS pico para pandas/openpyxl, pandas/calamine, openpyxl normal/read_only/write_only y xlsxwriter default/constant_memory.
- La forma de memoria detrás de esos picos: RSS muestreado cada 5 ms durante la vida completa del proceso para los cuatro modos de escritura.
- Cómo se ven realmente los workbooks generados: Excel real los imprime a PDF y el pipeline rasteriza las páginas (`results/renders/`).

## Estructura

```
scripts/quickstart.py          primer ejemplo autocontenido mostrado inline
scripts/make_fixture.py        workbook pequeño determinista + generador de input para benchmark
scripts/read_sheets.py         selección de hojas, todas las hojas, usecols y control de dtype
scripts/write_report.py        reporte formateado de varias hojas
scripts/append_sheet.py        ejemplo mínimo de append
scripts/stream_large.py        ejemplo de streaming con read_only
scripts/formula_cache.py       reproducción de fórmulas/cache y fixture con XML modificado
scripts/append_fidelity.py     matriz de supervivencia de artifacts al hacer append
scripts/roundtrip_types.py     matriz de round-trip de tipos
scripts/errors_lab.py          reproducción de excepciones reales
scripts/security_lab.py        experimentos de almacenamiento de fórmulas e inspección zip
scripts/benchmark_one.py       una operación aislada de benchmark
scripts/run_benchmarks.py      matriz en subprocesos con muestreo externo de RSS
scripts/make_charts.py         generador de evidencia SVG bilingüe
scripts/benchmark_series.py    medición de RSS en el tiempo para los cuatro modos de escritura
scripts/make_series_chart.py   generador SVG bilingüe de RSS en el tiempo
scripts/render_workbooks.py    pipeline de render de workbooks Excel COM -> PDF -> PNG
scripts/run_all.py             regenera toda la evidencia en una corrida
tests/test_lab.py              tests de comportamiento de los artefactos que usa el lector
results/                       outputs, transcripts, workbooks, JSON de benchmark y SVGs versionados
```

## Reproducir

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python -m pytest tests/test_lab.py -q
python scripts/run_all.py
```

`run_all.py` regenera los artefactos pequeños y después ejecuta la matriz completa: 9 operaciones × 2 tamaños × 3 repeticiones. En la máquina Windows medida tardó varios minutos porque las operaciones normales de openpyxl materializan worksheets grandes.

`render_workbooks.py` (también invocado por `run_all.py`) requiere Windows con Microsoft Excel instalado: maneja el Excel real por automatización COM. Todo lo demás del laboratorio es multiplataforma.

## Reproducibilidad de los renders

Los renders en `results/renders/` son artefactos dependientes de la máquina: el Excel real decide cómo imprime los booleanos (TRUE/FALSE vs VERDADERO/FALSO), cómo separa los decimales y cómo rasteriza las fuentes, así que los bytes de los PNG solo son estables para una combinación dada de Windows + Excel + locale. El entorno canónico queda registrado en `results/renders/render-manifest.json` (locale de Windows es-ES, LCID de UI de Office 3082, Excel 16.0) junto con el sha256 de cada página. Re-ejecutar `render_workbooks.py` en otro entorno produce bytes distintos sin que eso sea un defecto; el script avisa por stderr cuando el locale actual, el idioma de UI de Office o la versión de Excel difieren del canónico, pero no bloquea. Los renders regenerados solo deberían commitearse cuando cambian los workbooks fuente, no cuando cambia la máquina. Si alguna vez se migra deliberadamente el entorno canónico de render, hay que re-copiar los PNG a `public/assets/images/` del repo stack-practices-web y revisar los alt text EN/ES, porque citan VERDADERO/FALSO explícitamente.

## Entorno medido

Windows 11, 32 CPUs lógicas, 66 GB RAM, Python 3.15.2, pandas 3.1.2, openpyxl 3.1.5, xlsxwriter 3.3.6, python-calamine 0.10.0. El entorno exacto y las repeticiones crudas están en `results/benchmark-results.json`. Los absolutos dependen de la máquina; lo útil es la forma de las curvas.

## Resultados clave (2026-12-15)

- Leyendo 100K filas: mediana de pandas/calamine 0,51 s y 202 MB de RSS pico; pandas/openpyxl 3,40 s y 155 MB; openpyxl `read_only` 2,80 s manteniéndose en 104 MB.
- Escribiendo 100K filas: xlsxwriter default fue el más rápido (2,23 s, 202 MB). openpyxl `write_only` y xlsxwriter `constant_memory` se mantuvieron planos cerca de 94 MB, pero costaron 3,88 s y 2,89 s. pandas/openpyxl costó 6,99 s y 415 MB.
- openpyxl no calcula fórmulas. Sin valores cacheados, `data_only=True` devuelve `None`; pandas descarta las filas finales de fórmula que parecen vacías en el fixture. Después de insertar valores cacheados en el XML de la hoja, los mismos lectores devolvieron 60 y 20.
- En este harness, un chart y una imagen simples creados con openpyxl sobrevivieron tanto al append directo con openpyxl como al append con pandas. Macros, pivot tables, shapes y form controls no se midieron y siguen siendo una suposición insegura. El render impreso por Excel de la primera hoja, la que concentra los artefactos, es píxel a píxel idéntico en ambos workbooks post-append (`results/renders/`; la segunda hoja appendada difiere a propósito, porque cada camino escribe filas distintas).
- Forma de memoria en corridas únicas de escritura a 100K filas: openpyxl normal subió a 369 MB mientras se anexaban las filas y xlsxwriter default subió a 202 MB; openpyxl `write_only` y xlsxwriter `constant_memory` se mantuvieron planos cerca de 94 MB durante toda la corrida. Cada muestra está en `results/benchmark-series.json`.
- `=1+1` se convierte en celda de fórmula cuando se escribe de forma ingenua con openpyxl o con el `write()` genérico de xlsxwriter. Permanece como string cuando se fuerza `data_type` en openpyxl o xlsxwriter usa `strings_to_formulas=False` / `write_string()`.
