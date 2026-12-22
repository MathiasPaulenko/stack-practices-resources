# Robust HTML table extraction — Companion Code

Runnable companion for the StackPractices recipe
[Extract Paginated HTML Tables with Python and BeautifulSoup](https://stackpractices.com/recipes/python-web-scraping-beautifulsoup/).

`table_scraper.py` is a single-file CLI and importable library. It expands
`rowspan`/`colspan` into a rectangular grid, keeps missing cells empty,
deduplicates repeated header names, removes repeated header rows, preserves
full-width section rows as a `table_section` column, follows next-link
pagination, and writes CSV as UTF-8 or UTF-8-SIG.

## Run the demo

```bash
pip install -r requirements.txt
python table_scraper.py "https://www.scrapethissite.com/pages/forms/?page_num=1" \
  --max-pages 3 --delay 1 --parser lxml \
  --required team_name --min-rows 75 -o demo-output.csv
```

Verified output from 2026-12-22:

```text
page: 25 rows x 9 columns — https://www.scrapethissite.com/pages/forms/?page_num=1
page: 25 rows x 9 columns — https://www.scrapethissite.com/pages/forms/?page_num=2
page: 25 rows x 9 columns — https://www.scrapethissite.com/pages/forms/?page_num=3
wrote 75 rows to demo-output.csv
```

The exact CSV and terminal output are kept in `evidence/demo-output.csv` and
`evidence/demo-terminal.txt`.

## Evidence probes

```bash
python evidence/capture-live-pagination-probe.py
python evidence/render-pagination-timeline.py
python evidence/extract-fixture-excerpts.py
```

The first command makes real requests against the practice site. It rewrites
the demo CSV/terminal capture, records request timing, status, byte counts, and
User-Agent in `evidence/pagination-probe.json` and
`evidence/pagination-probe-requests.csv`, and captures a deliberate validation
failure in `evidence/validation-failure-terminal.txt`. The second command
renders the pagination timeline SVGs. The third regenerates the W3C poster and
accommodation CSV excerpts used in the recipe.

## Reproduce the correctness corpus

```bash
python -m pytest test_table_scraper.py -q
python run_corpus.py
python evidence/render-corpus-matrix.py
```

The frozen corpus contains six real pages and seven minimized reproductions;
one real page contributes two target tables, producing 14 extraction cases.
`fixtures/manifest.json` declares the expected row count, output width,
normalized headers, and sentinel cells for each case. Sidecar files
record each real page's URL, capture date, content type, and byte length.
`capture_fixtures.py` is only for intentionally refreshing those snapshots.

Current result:

| method | pass | partial | fail | mean score |
| --- | ---: | ---: | ---: | ---: |
| `tr`/`td` loop | 4 | 7 | 3 | 2.07/4 |
| `dict(zip(headers, cells))` | 5 | 6 | 3 | 1.93/4 |
| `pandas.read_html` | 5 | 7 | 2 | 2.64/4 |
| `table_scraper` + `html.parser` | 13 | 1 | 0 | 3.86/4 |
| `table_scraper` + `lxml` | 14 | 0 | 0 | 4.00/4 |
| `table_scraper` + `html5lib` | 14 | 0 | 0 | 4.00/4 |

This is a correctness corpus, not a speed benchmark. `pandas.read_html` is a
good choice for clean tables; the matrix shows where its type inference,
header handling, or parser failures change the extracted data.

## Useful options

```bash
python table_scraper.py URL \
  --table-selector "table.results" \
  --table-index 0 \
  --max-pages 10 \
  --include-links \
  --include-attrs \
  --include-source \
  --input-charset utf-8 \
  --page-template "https://example.test/items?page={page}" \
  --parser html5lib \
  --encoding utf-8-sig
```

Use `--parser html5lib` or `--parser lxml` for malformed markup. The stdlib
`html.parser` backend is fine for well-formed pages, but the corpus includes a
minimal unclosed-row case where it merges cells that the other parsers repair.

Before scraping a real site, check its `robots.txt` and Terms of Service,
identify your crawler honestly, and keep `--delay` respectful.
