# Generar reportes PDF en Python — Recursos companion

Harness ejecutable para la receta [Generar reportes PDF en Python](https://stackpractices.com/es/recipes/generate-pdf-report-python/).

El experimento principal genera el mismo reporte de ingresos con fpdf2 y ReportLab a partir de un CSV versionado, valida ambos PDF, reproduce fallos de layout, renderiza pruebas visuales desde los documentos generados y mide las cargas de trabajo con hyperfine.

## Archivos principales

| Archivo | Propósito |
| --- | --- |
| `generate_report_fpdf2.py` | Generador completo de reportes con fpdf2 usando `pdf.table()` |
| `generate_report_reportlab.py` | Implementación equivalente con ReportLab y Platypus |
| `verify_pdfs.py` | Valida páginas, metadata, totales, Unicode, wrapping y encabezados repetidos con `pypdf` |
| `batch_invoices.py` | Genera N facturas de una página con cualquiera de los dos motores |
| `benchmark.py` | Mide la generación de un reporte y de 100 facturas con hyperfine |
| `failure_modes.py` | Reproduce fallos de Unicode, ancho, wrapping, deprecación y peso de imágenes |
| `render_proof.py` | Renderiza las pruebas visuales WebP desde los PDF generados |
| `render_invoice_proof.py` | Renderiza la misma factura del lote desde ambos motores en una imagen comparativa |
| `plot_benchmark.py` | Genera los SVG de distribución del benchmark (desktop/móvil, EN/ES) desde el export crudo de hyperfine |
| `run_all.py` | Regenera dataset, PDF, verificación, fallos, imágenes y benchmark |
| `data/orders_report_fixture.csv` | Fixture determinista de 73 filas con texto largo, Unicode, CJK, cero y negativos |
| `assets/fonts/` | Subconjuntos de Noto Sans SC y licencia usados para la salida Unicode |

## Outputs

Los outputs versionados se produjeron el 2026-12-14 con Python 3.13.17, fpdf2 2.9.0, ReportLab 5.1.3, pandas 3.1.2 y matplotlib 3.11.2:

- `output/fpdf2_report.pdf` y `output/reportlab_report.pdf`
- `output/verification.txt` / `.json`
- `output/results.csv` / `.json` y exports crudos de hyperfine
- `output/failures/failure_modes.txt` / `.json` y PDF de fallos
- `output/report-proof-strip.webp` y `output/reportlab-wrap-proof.webp`
- `output/invoice-proof.webp` más los dos PDF de factura fuente en `output/invoice_proof/`
- `output/benchmark-distribution*.svg` (desktop/móvil, EN/ES)

## Ejecutarlo

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

python run_all.py
```

`run_all.py` incluye el benchmark. Instala primero [hyperfine](https://github.com/sharkdp/hyperfine) o ejecuta la validación rápida sin medición:

```bash
python run_all.py --skip-benchmark
```

Comandos individuales útiles:

```bash
python generate_report_fpdf2.py
python generate_report_reportlab.py
python verify_pdfs.py
python batch_invoices.py --engine fpdf2 --count 100
python batch_invoices.py --engine reportlab --count 100
python failure_modes.py
python render_proof.py
python render_invoice_proof.py
python plot_benchmark.py
```

## Variantes pequeñas independientes

Estos archivos son ejemplos pequeños, no el harness medido:

- `basic_fpdf2.py` — uso mínimo y moderno de fpdf2 con `text=`
- `styled_reportlab.py` — documento ReportLab pequeño con estilos
- `pdf_from_dataframe.py` — resumen de pandas renderizado como tabla ReportLab
- `header_footer.py` — numeración `Page X of Y` con un canvas personalizado
- `chart_report.py` — gráfico matplotlib en memoria embebido en un PDF
- `weasyprint_html.py` — ejemplo opcional de frontera HTML-to-PDF; se omite con un mensaje claro cuando faltan las bibliotecas nativas Pango/GLib

Los subconjuntos de fuentes se generan con `assets/fonts/build_unicode_font.py`. Están versionados para que el harness no necesite una instalación Noto del sistema; fontTools solo hace falta al regenerarlos si el fixture introduce caracteres nuevos.
