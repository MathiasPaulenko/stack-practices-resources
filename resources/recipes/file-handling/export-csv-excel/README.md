# Export CSV/Excel Lab — measured, not asserted

Companion lab for the StackPractices recipe [Streaming CSV vs XLSX Exports at Scale, Measured](https://stackpractices.com/recipes/export-csv-excel/). Every number on the page comes from running this harness. Nothing here is illustrative: if a script is mentioned, it runs and produces the published output.

## What this measures

- Peak memory (externally sampled RSS) and wall time exporting the same 500,000 rows as CSV or XLSX in Python, Node.js, and Java.
- Memory scaling shape (flat vs linear) across 50K/100K/250K/500K rows.
- Time-to-first-byte of a streaming CSV endpoint vs an XLSX endpoint over real HTTP.
- What actually happens when the row source dies mid-stream (truncated file, status 200) and when the client hangs up early (the query stops).
- CSV injection sanitization as two round-trip-tested contract modes.

## Layout

```
scripts/make_fixture.py      deterministic SQLite fixture (seed 42)
scripts/run_benchmarks.py    subprocess runner, external RSS sampling, writes results/
scripts/run_http_tests.py    TTFB / mid-stream failure / client abort tests
scripts/make_charts.py       regenerates the SVG evidence from results
python/bench_export.py       csv-stream, csv-buffered, pandas-memory, openpyxl-memory, openpyxl-writeonly
python/sanitize.py           machine/spreadsheet injection modes (OWASP 2026)
node/bench_export.cjs        fastcsv-stream, xlsx-memory
node/export_server.cjs       instrumented reference endpoint (Express + pipeline)
java/ExportBench.java        csv-stream, xssf-memory, sxssf-stream (Commons CSV + POI)
tests/test_sanitize.py       round-trip + prefix matrix tests
results/                     committed evidence: JSON, transcripts, SVGs
```

## Reproduce

```bash
python -m venv .venv && .venv/Scripts/pip install -r requirements.txt   # Windows
npm install                                                             # fast-csv, xlsx, express

python scripts/make_fixture.py --rows 500000
python scripts/run_benchmarks.py
python scripts/run_http_tests.py
python scripts/run_ttfb_scaling.py             # first-byte scaling evidence
.venv/Scripts/python scripts/run_java_lowmem.py   # -Xmx512m OOM evidence (Windows)
python tests/test_sanitize.py
python scripts/make_charts.py
```

Java needs a JDK 17+ (`java`/`javac` on PATH, or set `EXPORT_JAVA_HOME`) and the jars in `java/lib/` — versions pinned in `pom.xml`; the runner compiles with `javac` directly, no Maven required. The fixture (68 MB) is generated, not committed.

## Measured environment

Windows, 32 logical CPUs, 66 GB RAM, Python 3.15.2, Node 26.13.1, Java 21 (JBR), pandas 3.1.2, openpyxl 3.1.5, fast-csv 5.0.x, Apache POI 5.3.0, Commons CSV 1.11.0. Exact versions and methodology are embedded in `results/benchmark-results.json`. These are one machine's shapes — rerun on yours before quoting numbers.

## Key results (2026-12-09)

- Streaming CSV memory is flat (25 MB Python at any size); everything that materializes rows grows linearly — openpyxl normal workbook reaches 1.5 GB at 500K rows, `write_only` stays at 50 MB.
- Java with `-Xmx512m`: Commons CSV streaming and SXSSF complete 500K rows; XSSF dies with `OutOfMemoryError` (`results/java-lowmem.json`).
- SheetJS writes uncompressed zip entries by default — `{ compression: true }` took the sheet XML from 21.1 MB to 6.9 MB in verification.
- HTTP: streaming CSV first byte at 18 ms of an 84 ms response; XLSX first byte at 296 ms of 298 ms — nothing valid exists before the zip closes.
- TTFB scaling: medians of 3 repetitions per size — CSV streaming flat at 15-20 ms from 5K to 200K rows, buffered XLSX growing from 72 ms to ~1.5 s. Growth is roughly linear, not strictly monotonic; single-run datasets are too noisy for trend claims.
- Mid-stream database failure: 200 status, 6.5 MB truncated file vs 27 MB complete.
- Client abort after 64 KB: with `pipeline()` the server stopped reading at row 1,500 of 500,000.
