# Extraer texto de PDFs — benchmark de corpus

Recurso complementario de [Extraer Texto de PDFs en Python, JavaScript y Java](https://stackpractices.com/es/recipes/parse-pdf-files/).

Ocho PDFs sintéticos que rompen pipelines de extracción reales, ejecutados
contra siete combinaciones de librería y lenguaje. Cada número de la página
sale de este harness.

## Estructura

- `corpus/` — los ocho fixtures con sus notas de procedencia. Se regenera con
  `python generate_corpus.py`.
- `quickstart.py`, `quickstart.mjs`, `java/src/main/java/ExtractText.java` —
  los extractores copiables, uno por lenguaje.
- `run_benchmark.py` — harness de Python (pypdf, pdfplumber, pymupdf, pikepdf).
- `run_benchmark.mjs` — harness de Node (pdf-parse v2, pdf-parse v1 y pdf-lib).
- `java/` — harness de PDFBox, proyecto Maven (`PdfBenchmark.java`).
- `consolidate.py` — fusiona los tres JSON en `results/corpus-matrix.json`
  y `.csv`, con los hashes del corpus.
- `run_ocr_demo.sh` — aplica OCR al fixture escaneado con la imagen Docker
  oficial de ocrmypdf y escribe `results/scanned-ocr-output.pdf`.
- `examples/` — los snippets copiables de la página como scripts ejecutables:
  `extract_tables_loop.py`, `crop_two_columns.py` y `unlock_pikepdf.py`.
  Cada uno corre contra el corpus real.
- `test_examples.py` — ejecuta los tres ejemplos, verifica su salida y los
  compara byte a byte con los bloques inline de la página (EN y ES), así que
  cualquier drift en cualquiera de las dos direcciones falla en voz alta.
- `results/` — salidas commiteadas de la última corrida, para verificar la
  evidencia sin reejecutar nada.

## Ejecución

```bash
pip install -r requirements.txt
npm install

python generate_corpus.py   # solo si falta corpus/
python run_benchmark.py     # escribe results/python-results.json
node run_benchmark.mjs      # escribe results/node-results.json
cd java && mvn -q compile exec:java && cd ..   # escribe results/java-results.json
python consolidate.py       # escribe results/corpus-matrix.json/.csv
python test_examples.py     # corre examples/ y compara los bloques de la página byte a byte
```

El harness de Java necesita JDK 21+ y Maven. La demo de OCR necesita Docker.

## Lo que midió la última corrida

Las versiones de las librerías quedan pineadas en cada JSON de resultados.
Hallazgos principales:

- Todas las librerías en todos los lenguajes leen bien el texto simple a una columna.
- Todas fallan igual con el paper a dos columnas — líneas intercaladas —
  incluidos el `sort=True` de PyMuPDF y el `sortByPosition` de PDFBox.
  Solo el recorte geométrico recuperó el orden de lectura.
- `broken-encoding-cid.pdf` sale como basura en pypdf, pdfplumber, PyMuPDF
  y pdf-parse v2. PDFBox lo extrae correctamente — la única librería de
  cualquier lenguaje que lo logró.
- `malformed-truncated.pdf` lanza error en pypdf, pdfplumber y pdf-parse v2,
  pero PyMuPDF y PDFBox recuperan el texto completo.
- pdfplumber encuentra la tabla con bordes con la configuración por defecto
  pero pierde la borderless hasta cambiar `vertical_strategy`/`horizontal_strategy`
  a `"text"`; el `getTable()` de pdf-parse v2 no encontró tablas en ninguna.
- pdf-parse v1 ni siquiera abre estos archivos (`bad XRef entry` en los
  fixtures generados con fpdf2) y su import ESM crashea con el documentado
  ENOENT de `05-versions-space.pdf`. v2 corrige ambos.
- El fixture escaneado no produce texto en ninguna librería; tras `ocrmypdf`
  el mismo código de extracción recupera el texto completo.
