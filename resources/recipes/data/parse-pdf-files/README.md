# Parse PDF Files — corpus benchmark

Companion resource for [Parse PDF Files in Python, JavaScript and Java](https://stackpractices.com/recipes/parse-pdf-files/).

Eight synthetic PDFs that break real extraction pipelines, run through
seven library/language combinations. Every number on the page comes out
of this harness.

## Layout

- `corpus/` — the eight fixtures plus their provenance notes. Rebuild with
  `python generate_corpus.py`.
- `quickstart.py`, `quickstart.mjs`, `java/src/main/java/ExtractText.java` —
  the copy-paste extractors, one per language.
- `run_benchmark.py` — Python harness (pypdf, pdfplumber, pymupdf, pikepdf).
- `run_benchmark.mjs` — Node harness (pdf-parse v2, pdf-parse v1 and pdf-lib).
- `java/` — PDFBox harness, Maven project (`PdfBenchmark.java`).
- `consolidate.py` — merges the three JSON outputs into
  `results/corpus-matrix.json` and `.csv`, with corpus hashes.
- `run_ocr_demo.sh` — OCRs the scanned fixture with the official ocrmypdf
  Docker image and writes `results/scanned-ocr-output.pdf`.
- `examples/` — the copyable snippets from the recipe page as runnable
  scripts: `extract_tables_loop.py`, `crop_two_columns.py` and
  `unlock_pikepdf.py`. Each runs against the real corpus.
- `test_examples.py` — runs the three examples, checks their output and
  byte-compares them against the inline blocks of the recipe page (EN and
  ES), so drift in either direction fails loudly.
- `results/` — committed outputs of the last run, so the evidence can be
  checked without re-running anything.

## Run it

```bash
pip install -r requirements.txt
npm install

python generate_corpus.py   # only if corpus/ is missing
python run_benchmark.py     # writes results/python-results.json
node run_benchmark.mjs      # writes results/node-results.json
cd java && mvn -q compile exec:java && cd ..   # writes results/java-results.json
python consolidate.py       # writes results/corpus-matrix.json/.csv
python test_examples.py     # runs examples/ and byte-checks the page blocks
```

The Java harness needs a JDK 21+ and Maven. The OCR demo needs Docker.

## What the last run measured

Library versions are pinned in each results JSON. Headline findings:

- Every library in every language reads simple single-column text correctly.
- Every library fails the two-column paper in the same way — interleaved
  lines — including PyMuPDF's `sort=True` and PDFBox's `sortByPosition`.
  Only geometric cropping recovered the reading order.
- `broken-encoding-cid.pdf` comes out as garbage in pypdf, pdfplumber,
  PyMuPDF and pdf-parse v2. PDFBox extracts it correctly — the only
  library in any language that did.
- `malformed-truncated.pdf` raises in pypdf, pdfplumber and pdf-parse v2,
  but PyMuPDF and PDFBox recover the full text.
- pdfplumber finds the lattice table with default settings but misses the
  borderless one until `vertical_strategy`/`horizontal_strategy` switch to
  `"text"`; pdf-parse v2's `getTable()` found zero tables in either one.
- pdf-parse v1 cannot even open these files (`bad XRef entry` on the
  fpdf2-generated fixtures) and its ESM import crashes with the documented
  `05-versions-space.pdf` ENOENT trap. v2 fixes both.
- The scanned fixture yields no text anywhere; after `ocrmypdf` the same
  extraction code recovers the full text.
