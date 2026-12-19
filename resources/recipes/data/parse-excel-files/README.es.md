# Laboratorio de parsing Excel multi-lenguaje — el mismo workbook hostil, divergencia verificada

Laboratorio companion de la receta StackPractices [Parsear archivos Excel en Python, JavaScript y Java](https://stackpractices.com/es/recipes/parse-excel-files/). Los ejemplos inline de la página son byte-idénticos a archivos de este repo, y cada afirmación de comportamiento está respaldada por una transcripción o JSON en `results/`.

## Qué verifica esto

- Los tres snippets quickstart (Python/openpyxl, JavaScript/SheetJS, Java/Apache POI) corren tal como están impresos en la página, y sus salidas capturadas están commiteadas.
- Cómo se ve un workbook deliberadamente hostil — fechas en ambos sistemas de epoch, fórmulas con y sin resultados cacheados, celdas combinadas, strings vacíos, texto con ceros a la izquierda — para openpyxl, pandas (motores openpyxl y calamine), SheetJS (crudo y `cellDates`) y Apache POI (tipos crudos y `DataFormatter`). La salida condensada es `results/extraction-matrix.json`.
- Comportamiento de excepciones real por ecosistema para archivos inexistentes, archivos corruptos y nombres de hoja equivocados — incluyendo SheetJS parseando un archivo de texto renombrado sin lanzar error.
- Trampas de versión verificadas como vigentes: npm `xlsx` congelado en 0.18.5 vs el build CDN, el fallo ESM de `set_fs` en SheetJS, el aviso `Pandas4Warning` de cambio de motor en pandas, y xlrd 2.x rechazando `.xlsx`.
- Sensibilidad de locale de `DataFormatter`: el mismo float se renderiza `3,14` bajo el locale de sistema es-ES y `3.14` bajo `Locale.ROOT`/`Locale.US`.
- Tiempo de reloj y RSS pico para nueve operaciones de lectura sobre un workbook de 100.000 filas, en los tres lenguajes, con checksums de extracción que prueban que los lectores hicieron trabajo equivalente.

## Estructura

```
examples/quickstart.py          snippet python mostrado inline en la página
examples/quickstart.mjs         snippet javascript mostrado inline en la página
examples/stream_example.py      snippet streaming read_only mostrado inline
examples/stream_example.mjs     snippet streaming exceljs mostrado inline
src/main/java/Quickstart.java   snippet java mostrado inline en la página
src/main/java/ParseExcel.java   sonda de extracción POI (tipos crudos + DataFormatter)
src/main/java/ErrorsLab.java    sonda de comportamiento de errores POI
src/main/java/LocaleProbe.java  sonda de divergencia de locale de DataFormatter
src/main/java/BenchPoi.java     operaciones de benchmark poi-full / poi-sax
scripts/make_fixture.py         fixture hostil + generador del workbook de 100k filas
scripts/parse_openpyxl.py       sonda de extracción openpyxl (default + data_only)
scripts/parse_pandas.py         sonda de extracción pandas (openpyxl + calamine)
scripts/parse_sheetjs.mjs       sonda de extracción SheetJS (crudo + cellDates)
scripts/errors_lab.py           reproducción de errores python (KeyError, BadZipFile, xlrd, Pandas4Warning)
scripts/errors_lab.mjs          reproducción de errores javascript (ENOENT, archivo corrupto, hoja ausente)
scripts/errors_esm_trap.mjs     el fallo ESM de set_fs, verbatim
scripts/build_matrix.py         fusiona transcripciones de extracción en extraction-matrix.json
scripts/bench_op.py             una operación de benchmark python por proceso
scripts/bench.mjs               una operación de benchmark javascript por proceso
scripts/benchmark.py            matriz de subprocesos con muestreo externo de RSS
scripts/benchmark_series.py     captura de series (t, RSS) detrás del gráfico de formas
scripts/javaenv.py              lanzador java (mvn una vez para el classpath, luego java plano)
scripts/run_extract_all.py      regenera toda la evidencia de extracción/errores/quickstart
tests/test_lab.py               tests comportamentales que verifican las afirmaciones de la página
results/                        fixtures, transcripciones, matriz y JSON de benchmark commiteados
```

## Reproducir

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
npm install   # instala xlsx desde el CDN de SheetJS, ver package.json

python scripts/make_fixture.py            # fixtures + big.xlsx (excluido de git)
python scripts/run_extract_all.py         # transcripciones + matriz (necesita JDK + Maven una vez)
python scripts/benchmark.py 3             # la comparación medida, varios minutos
python -m pytest tests/test_lab.py -q     # verifica las afirmaciones de la página contra la evidencia
```

El lado Java compila con Maven (`pom.xml`, POI 5.5.1). `scripts/javaenv.py` ejecuta Maven una vez para resolver el classpath en `target/cp.txt` y luego lanza `java` plano — el benchmark mide la operación JVM, no el arranque de Maven. Si `mvn` no está en PATH, `javaenv.py` cae a una ruta Maven local hardcodeada de la máquina del laboratorio original; apúntala a tu propia instalación.

## Entorno medido

Windows 11, 32 CPUs lógicas, 66 GB RAM, Python 3.15.2, pandas 3.1.2, openpyxl 3.1.5, Node 26.13.1, SheetJS 0.20.3 (build CDN), ExcelJS 4.4.0, OpenJDK 21, Apache POI 5.5.1. El entorno exacto y las repeticiones crudas están en `results/benchmark-results.json`. Trata los números absolutos como específicos de la máquina; la forma es la parte útil.

## Resultados clave (2026-12-19)

- El mismo workbook es cuatro programas distintos según la librería: openpyxl devuelve objetos tipados (`datetime` para fechas, strings de fórmula en modo default), SheetJS devuelve seriales crudos y celdas físicamente ausentes, pandas aplana todo tipo de vaciedad a `NaN`, y POI reporta tipos de celda que nunca dicen "date" — más un `0.0` cacheado silencioso para fórmulas que ninguna app calculó jamás.
- La divergencia de fórmula-sin-cache es la peligrosa: `None` en openpyxl `data_only`, `NaN` en pandas, un objeto de celda ausente en SheetJS, y un cero de aspecto plausible en POI.
- SheetJS aceptó un archivo de texto plano renombrado a `.xlsx` sin lanzar error y expuso el texto como celda `A1` de una `Sheet1` inventada; openpyxl lanzó `BadZipFile` y POI lanzó `NotOfficeXmlFileException` sobre el mismo archivo.
- `cellDates: true` arregla la conversión de fechas de SheetJS incluyendo el epoch 1904, pero el serial float se nota: el `14:30:00` del fixture se lee como `14:29:59.999Z`.
- 100.000 filas × 8 columnas, mediana de reloj / RSS pico: openpyxl `read_only=True` 5,81 s a 63 MB vs los 7,33 s a 393 MB del modo normal; pandas/calamine la lectura completa más rápida (1,25 s) a 196 MB; ambos caminos SheetJS casi idénticos alrededor de 2,5 s y 460 MB (no existe lector streaming); streaming de ExcelJS 1,55 s a 210 MB; usermodel de POI el peso pesado con 1,7 GB de pico, reducido a la mitad por el camino SAX hasta 796 MB. Repeticiones crudas en `results/benchmark-results.json`.
