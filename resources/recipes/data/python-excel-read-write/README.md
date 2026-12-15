# Python Excel Workbook Lab — verified behavior, measured

Companion lab for the StackPractices recipe [Read and Write Excel Files in Python](https://stackpractices.com/recipes/python-excel-read-write/). The page's inline examples come from these scripts, and every behavior claim is backed by a file in `results/`.

## What this verifies

- The quickstart, sheet-selection, formatted-report, append, and streaming snippets run as printed on the page.
- What happens to formula cells before and after a workbook contains cached results.
- What survives when pandas or openpyxl appends a sheet to a formatted workbook.
- How common cell types round-trip through openpyxl, pandas/openpyxl, and pandas/calamine.
- Real exception types and messages for missing engines, `.xls` files, unknown sheets, append collisions, and corrupt zips.
- When `=1+1` is stored as a formula and when it is stored as text.
- Local read/write time and peak RSS for pandas/openpyxl, pandas/calamine, openpyxl normal/read_only/write_only, and xlsxwriter default/constant_memory.
- The memory shape behind those peaks: RSS sampled every 5 ms across whole process lifetimes for the four write modes.
- What the generated workbooks actually look like: real Excel prints them to PDF and the pipeline rasterizes the pages (`results/renders/`).

## Layout

```
scripts/quickstart.py          self-contained first example shown inline
scripts/make_fixture.py        deterministic small workbook + benchmark input generator
scripts/read_sheets.py         sheet selection, all sheets, usecols, dtype control
scripts/write_report.py        formatted multi-sheet report
scripts/append_sheet.py        minimal append example
scripts/stream_large.py        read_only streaming example
scripts/formula_cache.py       formula/cache reproduction and XML injection fixture
scripts/append_fidelity.py     append artifact-survival matrix
scripts/roundtrip_types.py     type round-trip matrix
scripts/errors_lab.py          real exception reproduction
scripts/security_lab.py        formula-storage and zip-inspection experiments
scripts/benchmark_one.py       one isolated benchmark operation
scripts/run_benchmarks.py      subprocess matrix with external RSS sampling
scripts/make_charts.py         bilingual SVG evidence generator
scripts/benchmark_series.py    RSS-over-time measurement for the four write modes
scripts/make_series_chart.py   bilingual RSS-over-time SVG generator
scripts/render_workbooks.py    Excel COM -> PDF -> PNG workbook render pipeline
scripts/run_all.py             refresh all evidence in one run
tests/test_lab.py              behavioral tests for the reader-facing artifacts
results/                       committed outputs, transcripts, workbooks, benchmark JSON, SVGs
```

## Reproduce

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

python -m pytest tests/test_lab.py -q
python scripts/run_all.py
```

`run_all.py` regenerates the small artifacts and then runs the full benchmark matrix: 9 operations × 2 sizes × 3 repetitions. On the measured Windows machine it took several minutes because openpyxl normal-mode operations materialize large worksheets.

`render_workbooks.py` (also invoked by `run_all.py`) requires Windows with Microsoft Excel installed: it drives real Excel through COM automation. Everything else in the lab is cross-platform.

## Render reproducibility

The renders in `results/renders/` are machine-dependent artifacts: real Excel decides how booleans print (TRUE/FALSE vs VERDADERO/FALSO), how decimals separate, and how fonts rasterize, so the PNG bytes are only stable for a given Windows + Excel + locale combination. The canonical environment is recorded in `results/renders/render-manifest.json` (Windows locale es-ES, Office UI LCID 3082, Excel 16.0) along with the sha256 of every page. Re-running `render_workbooks.py` in a different environment produces different bytes without that being a defect; the script warns on stderr when the current locale, Office UI language, or Excel version diverges from the canonical one, but it does not block. Regenerated renders should only be committed when the source workbooks change, not when the machine changes. If the canonical render environment is ever migrated deliberately, the PNGs must also be re-copied into `public/assets/images/` of the stack-practices-web repo and the EN/ES alt texts re-checked, because they cite VERDADERO/FALSO explicitly.

## Measured environment

Windows 11, 32 logical CPUs, 66 GB RAM, Python 3.15.2, pandas 3.1.2, openpyxl 3.1.5, xlsxwriter 3.3.6, python-calamine 0.10.0. Exact environment and raw repetitions are in `results/benchmark-results.json`. Treat absolute numbers as machine-specific; the shape is the useful part.

## Key results (2026-12-15)

- Reading 100K rows: pandas/calamine median 0.51 s and 202 MB peak RSS; pandas/openpyxl 3.40 s and 155 MB; openpyxl `read_only` 2.80 s while staying at 104 MB.
- Writing 100K rows: xlsxwriter default was fastest (2.23 s, 202 MB). openpyxl `write_only` and xlsxwriter `constant_memory` stayed flat at about 94 MB but cost 3.88 s and 2.89 s. pandas/openpyxl cost 6.99 s and 415 MB.
- openpyxl does not calculate formulas. Without cached values, `data_only=True` returns `None`; pandas drops the trailing empty-looking formula rows from the fixture. After cached values were inserted into the sheet XML, the same readers returned 60 and 20.
- In this harness, a simple openpyxl-created chart and image survived both direct openpyxl append and pandas append. Macros, pivot tables, shapes, and form controls were not measured and remain unsafe assumptions. The Excel-printed render of the artifact-laden first sheet is pixel-identical across both post-append workbooks (`results/renders/`; the appended second sheet differs by design, since each path writes different rows).
- Memory shape in single 100K-row write runs: openpyxl normal climbed to 369 MB while rows were appended and xlsxwriter default climbed to 202 MB; openpyxl `write_only` and xlsxwriter `constant_memory` stayed flat near 94 MB for the whole run. Every sample is in `results/benchmark-series.json`.
- `=1+1` becomes a formula cell when written naively by openpyxl or xlsxwriter's generic `write()`. It stays a string when openpyxl's `data_type` is forced or xlsxwriter uses `strings_to_formulas=False` / `write_string()`.
