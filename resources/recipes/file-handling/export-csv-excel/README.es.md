# Laboratorio de exportación CSV/Excel — medido, no afirmado

Companion de la receta de StackPractices [Exportar CSV en streaming vs XLSX a escala, medido](https://stackpractices.com/es/recipes/export-csv-excel/). Cada número de la página sale de ejecutar este harness. Nada aquí es ilustrativo: si un script se menciona, corre y produce la salida publicada.

## Qué mide

- Memoria pico (RSS muestreado externamente) y tiempo de ejecución exportando las mismas 500.000 filas como CSV o XLSX en Python, Node.js y Java.
- Forma de escalado de memoria (plana vs lineal) entre 50K/100K/250K/500K filas.
- Tiempo hasta el primer byte de un endpoint CSV en streaming vs uno XLSX sobre HTTP real.
- Qué pasa de verdad cuando la fuente de filas muere a mitad de stream (archivo truncado, estado 200) y cuando el cliente cuelga antes de tiempo (la query se detiene).
- Sanitización de inyección CSV como dos modos de contrato verificados con round-trip.

## Estructura

```
scripts/make_fixture.py      fixture SQLite determinista (seed 42)
scripts/run_benchmarks.py    runner de subprocesos, muestreo RSS externo, escribe results/
scripts/run_http_tests.py    tests TTFB / fallo mid-stream / aborto de cliente
scripts/make_charts.py       regenera la evidencia SVG desde results
python/bench_export.py       csv-stream, csv-buffered, pandas-memory, openpyxl-memory, openpyxl-writeonly
python/sanitize.py           modos machine/spreadsheet de inyección (OWASP 2026)
node/bench_export.cjs        fastcsv-stream, xlsx-memory
node/export_server.cjs       endpoint de referencia instrumentado (Express + pipeline)
java/ExportBench.java        csv-stream, xssf-memory, sxssf-stream (Commons CSV + POI)
tests/test_sanitize.py       tests de round-trip + matriz de prefijos
results/                     evidencia commiteada: JSON, transcripts, SVGs
```

## Reproducir

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # Windows
npm install                                                             # fast-csv, xlsx, express

python scripts/make_fixture.py --rows 500000
python scripts/run_benchmarks.py
python scripts/run_http_tests.py
python scripts/run_ttfb_scaling.py             # evidencia de escalado del primer byte
.venv/Scripts/python scripts/run_java_lowmem.py   # evidencia OOM con -Xmx512m (Windows)
python tests/test_sanitize.py
python scripts/make_charts.py
```

Java necesita un JDK 17+ (`java`/`javac` en PATH, o define `EXPORT_JAVA_HOME`) y los jars de `java/lib/` — versiones fijadas en `pom.xml`; el runner compila con `javac` directamente, sin Maven. El fixture (68 MB) se genera, no se commitea.

## Entorno medido

Windows, 32 CPUs lógicas, 66 GB RAM, Python 3.15.2, Node 26.13.1, Java 21 (JBR), pandas 3.1.2, openpyxl 3.1.5, fast-csv 5.0.x, Apache POI 5.3.0, Commons CSV 1.11.0. Versiones exactas y metodología embebidas en `results/benchmark-results.json`. Son las formas de una máquina — reejecuta en la tuya antes de citar números.

## Resultados clave (2026-12-09)

- La memoria del CSV en streaming es plana (25 MB en Python a cualquier tamaño); todo lo que materializa filas crece linealmente — el workbook openpyxl normal llega a 1,5 GB a 500K filas, `write_only` se queda en 50 MB.
- Java con `-Xmx512m`: Commons CSV en streaming y SXSSF completan 500K filas; XSSF muere con `OutOfMemoryError` (`results/java-lowmem.json`).
- SheetJS escribe entradas zip sin comprimir por defecto — `{ compression: true }` bajó el XML de la hoja de 21,1 MB a 6,9 MB en la verificación.
- HTTP: primer byte del CSV en streaming a los 18 ms de una respuesta de 84 ms; primer byte del XLSX a los 296 ms de 298 ms — no existe nada válido antes de que el zip se cierre.
- Escalado TTFB: medianas de 3 repeticiones por tamaño — CSV en streaming plano a 15-20 ms de 5K a 200K filas, XLSX buffered creciendo de 72 ms a ~1,5 s. El crecimiento es aproximadamente lineal, no estrictamente monótono; los datasets de una sola corrida son demasiado ruidosos para afirmaciones de tendencia.
- Fallo de base de datos a mitad de stream: estado 200, archivo truncado de 6,5 MB contra 27 MB completo.
- Aborto de cliente tras 64 KB: con `pipeline()` el servidor dejó de leer en la fila 1.500 de 500.000.
