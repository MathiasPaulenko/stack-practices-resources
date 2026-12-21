"""Render corpus-results.json as stable desktop and mobile SVG matrices."""

import json
import textwrap
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / "corpus-results.json"

METHOD_ORDER = [
    "naive_loop",
    "zip_headers",
    "pandas_read_html",
    "robust_html_parser",
    "robust_lxml",
    "robust_html5lib",
]

METHOD_LABELS = {
    "naive_loop": ("tr/td loop", "loop"),
    "zip_headers": ("dict(zip)", "zip"),
    "pandas_read_html": ("pandas", "pd"),
    "robust_html_parser": ("BS html.parser", "hp"),
    "robust_lxml": ("BS lxml", "lx"),
    "robust_html5lib": ("BS html5lib", "h5"),
}

DESKTOP_HEADER_LINES = {
    "naive_loop": ["tr/td", "loop"],
    "zip_headers": ["dict(zip)"],
    "pandas_read_html": ["pandas"],
    "robust_html_parser": ["BS", "html.parser"],
    "robust_lxml": ["BS lxml"],
    "robust_html5lib": ["BS html5lib"],
}

ROW_LABELS = {
    "en": {
        "scrapethissite-forms-page1": "Paginated stats",
        "w3c-production-grid": "Grouped headers",
        "w3c-poster-rowspan": "Rowspan catalog",
        "w3c-multi-level-accommodation": "Sectioned table",
        "wikipedia-prime-ministers": "Wikipedia sticky headers",
        "iana-service-ports": "Clean wide registry",
        "mdn-table-properties": "Headerless properties",
        "minimized-unclosed-row": "Unclosed rows",
        "minimized-missing-cells": "Missing trailing cells",
        "minimized-duplicate-headers": "Duplicate headers",
        "minimized-repeated-header-rows": "Repeated headers",
        "minimized-nested-layout": "Nested layout table",
        "minimized-invalid-spans": "Invalid spans",
        "minimized-latin1-no-charset": "Latin-1 bytes",
    },
    "es": {
        "scrapethissite-forms-page1": "Estadísticas paginadas",
        "w3c-production-grid": "Headers agrupados",
        "w3c-poster-rowspan": "Catálogo con rowspan",
        "w3c-multi-level-accommodation": "Tabla con secciones",
        "wikipedia-prime-ministers": "Headers sticky de Wikipedia",
        "iana-service-ports": "Registro limpio y ancho",
        "mdn-table-properties": "Propiedades sin header",
        "minimized-unclosed-row": "Filas sin cerrar",
        "minimized-missing-cells": "Celdas finales ausentes",
        "minimized-duplicate-headers": "Headers duplicados",
        "minimized-repeated-header-rows": "Headers repetidos",
        "minimized-nested-layout": "Tabla dentro de layout",
        "minimized-invalid-spans": "Spans inválidos",
        "minimized-latin1-no-charset": "Bytes Latin-1",
    },
}

LABELS = {
    "en": {
        "title": "Correctness corpus: 14 frozen HTML tables",
        "subtitle": "Rows, output width, normalized headers and sentinel cells · measured",
        "pass": "pass",
        "partial": "partial",
        "fail": "fail",
        "source": "Source: corpus-results.json and fixtures/manifest.json in this repository",
        "legend": "Score = passed checks out of 4. Lower scores are worse, not slower.",
        "fixture": "fixture",
        "mobile_methods": [
            "loop = tr/td loop · zip = dict(zip)",
            "pd = pandas · hp = BS html.parser",
            "lx = BS lxml · h5 = BS html5lib",
        ],
    },
    "es": {
        "title": "Corpus de exactitud: 14 tablas HTML congeladas",
        "subtitle": "Filas, ancho de salida, headers normalizados y celdas centinela · medido",
        "pass": "pass",
        "partial": "parcial",
        "fail": "falla",
        "source": "Fuente: corpus-results.json y fixtures/manifest.json en este repositorio",
        "legend": "Score = checks superados de 4. Un score menor es peor, no más lento.",
        "fixture": "fixture",
        "mobile_methods": [
            "loop = tr/td loop · zip = dict(zip)",
            "pd = pandas · hp = BS html.parser",
            "lx = BS lxml · h5 = BS html5lib",
        ],
    },
}

COLORS = {
    "pass": ("#188038", "#e8f5ec", "#ffffff"),
    "partial": ("#b26a00", "#fff4d6", "#3d3300"),
    "fail": ("#c5221f", "#fdeceb", "#ffffff"),
}


def status_text(result: dict, labels: dict) -> str:
    if result.get("error"):
        return "error"
    return f"{result['score']}/4 {labels[result['status']]}"


def render(lang: str) -> str:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    labels = LABELS[lang]
    fixtures = data["fixtures"]
    width = 1100
    label_x = 32
    label_width = 285
    cell_width = 116
    gap = 10
    first_cell_x = label_x + label_width + 18
    row_height = 36
    top = 122
    height = top + row_height * len(fixtures) + 82

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(labels["title"])}</title>',
        f'<desc id="desc">{escape(labels["legend"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{label_x}" y="38" font-family="Arial, sans-serif" font-size="25" font-weight="700" fill="#172033">{escape(labels["title"])}</text>',
        f'<text x="{label_x}" y="64" font-family="Arial, sans-serif" font-size="15" fill="#5c667a">{escape(labels["subtitle"])}: {escape(data["methodology"]["measuredAt"])}</text>',
        f'<text x="{label_x}" y="100" font-family="Arial, sans-serif" font-size="14.5" font-weight="700" fill="#5c667a">{escape(labels["fixture"])}</text>',
    ]

    for method_index, method in enumerate(METHOD_ORDER):
        x = first_cell_x + method_index * (cell_width + gap)
        header_lines = DESKTOP_HEADER_LINES[method]
        line_ys = [98] if len(header_lines) == 1 else [88, 106]
        for header_line, line_y in zip(header_lines, line_ys):
            parts.append(
                f'<text x="{x + cell_width / 2}" y="{line_y}" font-family="Consolas, monospace" font-size="14.5" font-weight="700" fill="#5c667a" text-anchor="middle">{escape(header_line)}</text>'
            )

    for row_index, fixture in enumerate(fixtures):
        y = top + row_index * row_height
        row_label = ROW_LABELS[lang][fixture["id"]]
        parts.extend([
            f'<rect x="{label_x - 8}" y="{y - 4}" width="{width - 48}" height="31" rx="6" fill="{"#f7f8fa" if row_index % 2 == 0 else "#ffffff"}"/>',
            f'<text x="{label_x}" y="{y + 17}" font-family="Arial, sans-serif" font-size="14.5" fill="#172033">{escape(row_label)}</text>',
        ])
        for method_index, method in enumerate(METHOD_ORDER):
            result = fixture["results"][method]
            status = result["status"]
            border, soft, foreground = COLORS[status]
            x = first_cell_x + method_index * (cell_width + gap)
            parts.extend([
                f'<rect x="{x}" y="{y}" width="{cell_width}" height="25" rx="12.5" fill="{soft}" stroke="{border}" stroke-width="1"/>',
                f'<text x="{x + cell_width / 2}" y="{y + 17}" font-family="Arial, sans-serif" font-size="14.5" font-weight="700" fill="{border}" text-anchor="middle">{escape(status_text(result, labels))}</text>',
            ])

    summary = data["summary"]
    robust = summary["robust_html5lib"]
    pandas = summary["pandas_read_html"]
    footer = (
        f"html5lib {robust['pass']}/{len(fixtures)} pass · "
        f"pandas {pandas['pass']}/{len(fixtures)} pass · {labels['legend']}"
    )
    parts.extend([
        f'<text x="{label_x}" y="{height - 46}" font-family="Arial, sans-serif" font-size="14.5" font-weight="700" fill="#172033">{escape(footer)}</text>',
        f'<text x="{label_x}" y="{height - 21}" font-family="Arial, sans-serif" font-size="14" fill="#5c667a">{escape(labels["source"])}</text>',
        '</svg>',
    ])
    return "\n".join(parts) + "\n"


def render_mobile(lang: str) -> str:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    labels = LABELS[lang]
    fixtures = data["fixtures"]
    width = 420
    label_width = 132
    cell_width = 36
    gap = 4
    first_cell_x = 20 + label_width + 6
    row_height = 54
    top = 136

    summary = data["summary"]
    robust = summary["robust_html5lib"]
    pandas = summary["pandas_read_html"]
    summary_line = f"html5lib {robust['pass']}/{len(fixtures)} pass · pandas {pandas['pass']}/{len(fixtures)} pass"
    footer_lines = (
        labels["mobile_methods"]
        + [summary_line]
        + textwrap.wrap(labels["legend"], width=48)
        + textwrap.wrap(labels["source"], width=48)
    )
    height = top + row_height * len(fixtures) + 24 + len(footer_lines) * 19 + 12

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(labels["title"])}</title>',
        f'<desc id="desc">{escape(labels["legend"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]
    title_lines = textwrap.wrap(labels["title"], width=34)
    y = 31
    for line in title_lines:
        parts.append(f'<text x="20" y="{y}" font-family="Arial, sans-serif" font-size="20" font-weight="700" fill="#172033">{escape(line)}</text>')
        y += 24
    parts.extend([
        f'<text x="20" y="{y + 6}" font-family="Arial, sans-serif" font-size="14" fill="#5c667a">{escape(data["methodology"]["measuredAt"])} · score /4</text>',
        f'<text x="20" y="120" font-family="Arial, sans-serif" font-size="14.5" font-weight="700" fill="#5c667a">{escape(labels["fixture"])}</text>',
    ])

    for method_index, method in enumerate(METHOD_ORDER):
        x = first_cell_x + method_index * (cell_width + gap)
        parts.append(
            f'<text x="{x + cell_width / 2}" y="120" font-family="Consolas, monospace" font-size="14.5" font-weight="700" fill="#5c667a" text-anchor="middle">{escape(METHOD_LABELS[method][1])}</text>'
        )

    for row_index, fixture in enumerate(fixtures):
        y = top + row_index * row_height
        row_label = ROW_LABELS[lang][fixture["id"]]
        row_lines = textwrap.wrap(row_label, width=18, break_long_words=False, break_on_hyphens=False)
        line_ys = [y + 18] if len(row_lines) == 1 else [y + 13, y + 32]
        parts.append(
            f'<rect x="12" y="{y - 4}" width="{width - 24}" height="48" rx="6" fill="{"#f7f8fa" if row_index % 2 == 0 else "#ffffff"}"/>'
        )
        for row_line, line_y in zip(row_lines, line_ys):
            parts.append(
                f'<text x="20" y="{line_y}" font-family="Arial, sans-serif" font-size="14.5" fill="#172033">{escape(row_line)}</text>'
            )
        for method_index, method in enumerate(METHOD_ORDER):
            result = fixture["results"][method]
            status = result["status"]
            border, soft, _foreground = COLORS[status]
            x = first_cell_x + method_index * (cell_width + gap)
            parts.extend([
                f'<rect x="{x}" y="{y + 8}" width="{cell_width}" height="24" rx="12" fill="{soft}" stroke="{border}" stroke-width="1"/>',
                f'<text x="{x + cell_width / 2}" y="{y + 25}" font-family="Arial, sans-serif" font-size="14.5" font-weight="700" fill="{border}" text-anchor="middle">{result["score"] if not result.get("error") else "!"}</text>',
            ])

    footer_y = top + row_height * len(fixtures) + 26
    for line in footer_lines:
        parts.append(f'<text x="20" y="{footer_y}" font-family="Arial, sans-serif" font-size="14.5" fill="#172033">{escape(line)}</text>')
        footer_y += 19
    parts.append('</svg>')
    return "\n".join(parts) + "\n"

def main() -> None:
    (HERE / "correctness-matrix.svg").write_text(render("en"), encoding="utf-8")
    (HERE / "correctness-matrix.es.svg").write_text(render("es"), encoding="utf-8")
    (HERE / "correctness-matrix-mobile.svg").write_text(render_mobile("en"), encoding="utf-8")
    (HERE / "correctness-matrix-mobile.es.svg").write_text(render_mobile("es"), encoding="utf-8")


if __name__ == "__main__":
    main()
