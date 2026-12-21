# Extracción robusta de tablas HTML — Código complementario

Código ejecutable que acompaña a la receta de StackPractices
[Extraer tablas HTML paginadas con Python y BeautifulSoup](https://stackpractices.com/es/recipes/python-web-scraping-beautifulsoup/).

`table_scraper.py` es un CLI y una librería importable en un solo archivo.
Expande `rowspan`/`colspan` en una grilla rectangular, conserva las celdas
ausentes como vacías, desduplica headers repetidos, elimina filas de header
repetidas dentro de los datos, convierte las filas de sección de ancho completo
en una columna `table_section`, sigue paginación por enlace siguiente y escribe
CSV en UTF-8 o UTF-8-SIG.

## Ejecutar la demo

```bash
pip install -r requirements.txt
python table_scraper.py "https://www.scrapethissite.com/pages/forms/?page_num=1" \
  --max-pages 3 --delay 1 --parser lxml \
  --required team_name --min-rows 75 -o demo-output.csv
```

Salida verificada el 2026-12-21:

```text
page: 25 rows x 9 columns — https://www.scrapethissite.com/pages/forms/?page_num=1
page: 25 rows x 9 columns — https://www.scrapethissite.com/pages/forms/?page_num=2
page: 25 rows x 9 columns — https://www.scrapethissite.com/pages/forms/?page_num=3
wrote 75 rows to demo-output.csv
```

El CSV exacto y la salida de terminal quedaron en `evidence/demo-output.csv` y
`evidence/demo-terminal.txt`.

## Reproducir el corpus de corrección

```bash
python -m pytest test_table_scraper.py -q
python run_corpus.py
python evidence/render-corpus-matrix.py
```

El corpus congelado contiene seis páginas reales y siete reproducciones
minimizadas; una página real aporta dos tablas objetivo, así que el total es 14
casos de extracción. `fixtures/manifest.json` declara la cantidad de filas
esperada, el ancho de salida, los headers normalizados y las celdas centinela
de cada caso. Los sidecars registran URL, fecha de captura, content type y bytes
de cada página real. `capture_fixtures.py` existe solo para refrescar esos
snapshots de forma intencional.

Resultado actual:

| método | pass | parcial | falla | score medio |
| --- | ---: | ---: | ---: | ---: |
| loop de `tr`/`td` | 4 | 7 | 3 | 2.07/4 |
| `dict(zip(headers, cells))` | 5 | 6 | 3 | 1.93/4 |
| `pandas.read_html` | 5 | 7 | 2 | 2.64/4 |
| `table_scraper` + `html.parser` | 13 | 1 | 0 | 3.86/4 |
| `table_scraper` + `lxml` | 14 | 0 | 0 | 4.00/4 |
| `table_scraper` + `html5lib` | 14 | 0 | 0 | 4.00/4 |

Es un corpus de corrección, no un benchmark de velocidad. `pandas.read_html`
es una buena opción para tablas limpias; la matriz muestra dónde su inferencia
de tipos, su manejo de headers o los errores del parser cambian los datos
extraídos.

## Opciones útiles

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

Usa `--parser html5lib` o `--parser lxml` para markup malformado. El backend
`html.parser` de la stdlib alcanza para páginas bien formadas, pero el corpus
incluye un caso mínimo de filas sin cerrar donde fusiona celdas que los otros
parsers reparan.

Antes de scrapear un sitio real, revisa su `robots.txt` y sus términos de
servicio, identifica tu crawler honestamente y mantén un `--delay` respetuoso.
