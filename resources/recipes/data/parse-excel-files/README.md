# Cross-language Excel parsing lab — same hostile workbook, verified divergence

Companion lab for the StackPractices recipe [Parse Excel Files in Python, JavaScript, and Java](https://stackpractices.com/recipes/parse-excel-files/). The page's inline examples are byte-identical to files in this repo, and every behavior claim is backed by a transcript or JSON in `results/`.

## What this verifies

- The three quickstart snippets (Python/openpyxl, JavaScript/SheetJS, Java/Apache POI) run as printed on the page, and their captured outputs are committed.
- What one deliberately hostile workbook — dates in both epoch systems, formulas with and without cached results, merged cells, empty strings, leading-zero text — looks like to openpyxl, pandas (openpyxl and calamine engines), SheetJS (raw and `cellDates`), and Apache POI (raw types and `DataFormatter`). The condensed output is `results/extraction-matrix.json`.
- Real exception behavior per ecosystem for missing files, corrupt files, and wrong sheet names — including SheetJS parsing a renamed text file without throwing.
- Version traps verified current: npm `xlsx` frozen at 0.18.5 vs the CDN build, the SheetJS ESM `set_fs` failure, the pandas `Pandas4Warning` engine-change notice, and xlrd 2.x refusing `.xlsx`.
- `DataFormatter` locale sensitivity: the same float renders `3,14` under the es-ES system locale and `3.14` under `Locale.ROOT`/`Locale.US`.
- Wall time and peak RSS for nine read operations over a 100,000-row workbook, across all three languages, with extraction checksums proving the readers did equivalent work.

## Layout

```
examples/quickstart.py          python snippet shown inline on the page
examples/quickstart.mjs         javascript snippet shown inline on the page
examples/stream_example.py      read_only streaming snippet shown inline
examples/stream_example.mjs     exceljs streaming snippet shown inline
src/main/java/Quickstart.java   java snippet shown inline on the page
src/main/java/ParseExcel.java   POI extraction probe (raw types + DataFormatter)
src/main/java/ErrorsLab.java    POI error-behavior probe
src/main/java/LocaleProbe.java  DataFormatter locale-divergence probe
src/main/java/BenchPoi.java     poi-full / poi-sax benchmark operations
scripts/make_fixture.py         hostile fixture + 100k-row workbook generator
scripts/parse_openpyxl.py       openpyxl extraction probe (default + data_only)
scripts/parse_pandas.py         pandas extraction probe (openpyxl + calamine)
scripts/parse_sheetjs.mjs       SheetJS extraction probe (raw + cellDates)
scripts/errors_lab.py           python error reproduction (KeyError, BadZipFile, xlrd, Pandas4Warning)
scripts/errors_lab.mjs          javascript error reproduction (ENOENT, corrupt file, missing sheet)
scripts/errors_esm_trap.mjs     the set_fs ESM failure, verbatim
scripts/build_matrix.py         merges extraction transcripts into extraction-matrix.json
scripts/bench_op.py             one python benchmark operation per process
scripts/bench.mjs               one javascript benchmark operation per process
scripts/benchmark.py            subprocess matrix with external RSS sampling
scripts/benchmark_series.py     (t, RSS) time-series capture behind the shapes chart
scripts/javaenv.py              java launcher (mvn once for classpath, then plain java)
scripts/run_extract_all.py      regenerate all extraction/error/quickstart evidence
tests/test_lab.py               behavioral tests asserting the page's claims
results/                        committed fixtures, transcripts, matrix, benchmark JSON
```

## Reproduce

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
npm install   # installs xlsx from the SheetJS CDN, see package.json

python scripts/make_fixture.py            # fixtures + big.xlsx (excluded from git)
python scripts/run_extract_all.py         # transcripts + matrix (needs JDK + Maven once)
python scripts/benchmark.py 3             # the measured comparison, several minutes
python -m pytest tests/test_lab.py -q     # assert the page's claims against the evidence
```

The Java side compiles with Maven (`pom.xml`, POI 5.5.1). `scripts/javaenv.py` runs Maven once to resolve the classpath into `target/cp.txt` and then launches plain `java` — the benchmark measures the JVM operation, not Maven's startup. If `mvn` is not on PATH, `javaenv.py` falls back to a hardcoded local Maven path used on the original lab machine; point it at your own install.

## Measured environment

Windows 11, 32 logical CPUs, 66 GB RAM, Python 3.15.2, pandas 3.1.2, openpyxl 3.1.5, Node 26.13.1, SheetJS 0.20.3 (CDN build), ExcelJS 4.4.0, OpenJDK 21, Apache POI 5.5.1. Exact environment and raw repetitions are in `results/benchmark-results.json`. Treat absolute numbers as machine-specific; the shape is the useful part.

## Key results (2026-12-19)

- The same workbook is four different programs depending on the library: openpyxl returns typed objects (`datetime` for dates, formula strings in default mode), SheetJS returns raw serials and physically absent cells, pandas flattens every kind of emptiness to `NaN`, and POI reports cell types that never say "date" — plus a silent `0.0` cached value for formulas no app ever calculated.
- The uncached-formula divergence is the dangerous one: `None` in openpyxl `data_only`, `NaN` in pandas, an absent cell object in SheetJS, and a plausible-looking zero in POI.
- SheetJS accepted a plain text file renamed to `.xlsx` without throwing and exposed the text as cell `A1` of an invented `Sheet1`; openpyxl raised `BadZipFile` and POI raised `NotOfficeXmlFileException` on the same file.
- `cellDates: true` fixes SheetJS date conversion including the 1904 epoch, but the float serial shows through: the fixture's `14:30:00` reads back as `14:29:59.999Z`.
- 100,000 rows × 8 columns, median wall / peak RSS: openpyxl `read_only=True` 5.81 s at 63 MB vs normal mode's 7.33 s at 393 MB; pandas/calamine the fastest full read (1.25 s) at 196 MB; both SheetJS paths nearly identical around 2.5 s and 460 MB (no streaming reader exists); ExcelJS streaming 1.55 s at 210 MB; POI usermodel the heavyweight at 1.7 GB peak, halved by the SAX path to 796 MB. Raw repetitions in `results/benchmark-results.json`.
