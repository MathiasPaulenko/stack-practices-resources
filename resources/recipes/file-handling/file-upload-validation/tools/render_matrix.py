#!/usr/bin/env python3
"""Render the measured upload-validation matrix as localized SVG assets."""

from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path

LAYER_COLUMNS = [
    ("size", {"en": "size", "es": "tamaño"}),
    ("filename", {"en": "filename", "es": "nombre"}),
    ("extension", {"en": "ext", "es": "ext"}),
    ("declared_mime", {"en": "MIME", "es": "MIME"}),
    ("magic_bytes", {"en": "magic", "es": "firma"}),
    ("structure", {"en": "parse", "es": "parseo"}),
    ("image_policy", {"en": "image", "es": "imagen"}),
    ("svg_content", {"en": "SVG", "es": "SVG"}),
    ("archive_policy", {"en": "ZIP", "es": "ZIP"}),
]

TEXT = {
    "en": {
        "title": "Adversarial upload validation matrix",
        "subtitle": "{count} fixtures · same accept/reject decision in Python, Node.js, and Java",
        "pass": "pass",
        "fail": "reject",
        "skip": "not reached / not applicable",
        "summary": "Full pipeline: {invalid}/{invalid_total} invalid accepted · {valid}/{valid_total} valid accepted",
        "footer": "Measured {date} · {python} · {node} · {java}",
        "mobile_title": "Upload validation matrix",
        "mobile_subtitle": "{count} fixtures · same decision in Python, Node.js, Java",
        "mobile_note": "Split into two panels for narrow screens",
        "mobile_footer_measured": "Measured {date} · {python}",
        "mobile_footer_runtimes": "{node} · {java}",
    },
    "es": {
        "title": "Matriz adversarial de validación de subidas",
        "subtitle": "{count} fixtures · misma decisión de aceptar/rechazar en Python, Node.js y Java",
        "pass": "pasa",
        "fail": "rechaza",
        "skip": "no llega / no aplica",
        "summary": "Pipeline completa: {invalid}/{invalid_total} inválidos aceptados · {valid}/{valid_total} válidos aceptados",
        "footer": "Medido el {date} · {python} · {node} · {java}",
        "mobile_title": "Matriz de validación de subidas",
        "mobile_subtitle": "{count} fixtures · misma decisión en Python, Node.js y Java",
        "mobile_note": "Dividida en dos paneles para pantallas estrechas",
        "mobile_footer_measured": "Medido el {date} · {python}",
        "mobile_footer_runtimes": "{node} · {java}",
    },
}

MOBILE_ROW_LABELS = {
    "valid-png": "valid-png",
    "valid-jpeg": "valid-jpeg",
    "valid-pdf": "valid-pdf",
    "valid-svg": "valid-svg",
    "valid-archive": "valid-archive",
    "zero-byte-png": "zero-byte",
    "honest-text-as-png": "honest-text",
    "renamed-text-as-png": "renamed-text",
    "truncated-png": "truncated-png",
    "magic-only-png": "magic-only",
    "pixel-flood-png": "pixel-flood",
    "exif-gps-jpeg": "exif-gps",
    "svg-script": "svg-script",
    "svg-external-reference": "svg-external",
    "svg-entity": "svg-entity",
    "zip-slip": "zip-slip",
    "zip-bomb": "zip-bomb",
    "zip-too-many-entries": "zip-entries",
    "zip-symlink": "zip-symlink",
    "php-double-extension": "php-double-ext",
    "path-separator-filename": "path-separator",
    "windows-reserved-filename": "windows-reserved",
    "unicode-rlo-filename": "unicode-rlo",
    "trailing-dot-filename": "trailing-dot",
}

MOBILE_HEADERS = {
    "en": {
        "size": "size",
        "filename": "name",
        "extension": "ext",
        "declared_mime": "MIME",
        "magic_bytes": "magic",
        "structure": "parse",
        "image_policy": "image",
        "svg_content": "SVG",
        "archive_policy": "ZIP",
    },
    "es": {
        "size": "tamaño",
        "filename": "nombre",
        "extension": "ext",
        "declared_mime": "MIME",
        "magic_bytes": "firma",
        "structure": "parseo",
        "image_policy": "imagen",
        "svg_content": "SVG",
        "archive_policy": "ZIP",
    },
}

MOBILE_PANELS = {
    "en": ["Identity and signature checks", "Structure and format policy"],
    "es": ["Identidad y firma", "Estructura y política de formato"],
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def combined_image_status(layers: dict) -> str:
    statuses = [layers[key]["status"] for key in ("image_dimensions", "image_privacy")]
    if "fail" in statuses:
        return "fail"
    if "pass" in statuses:
        return "pass"
    return "not_evaluated"


def status_for(row: dict, column: str) -> str:
    if column == "image_policy":
        return combined_image_status(row["layers"])
    return row["layers"][column]["status"]


def trim(value: str, length: int) -> str:
    return value if len(value) <= length else value[: length - 1] + "…"


def svg_style() -> str:
    return "text{font-family:Inter,Segoe UI,Arial,sans-serif;fill:#172033}.title{font-weight:700}.subtitle{fill:#526071}.header{font-weight:650;fill:#4b5568}.row{fill:#2f3a4d}.small{fill:#626d80}.celltext{font-weight:700;text-anchor:middle}.legend{font-size:11px;fill:#4b5568}"


def svg_header(width: int, height: int, text: dict, row_count: int) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(text["title"])}</title>',
        f'<desc id="desc">{esc(text["subtitle"].format(count=row_count))}</desc>',
        "<style>",
        svg_style(),
        "</style>",
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
    ]


def svg_cell(parts: list[str], row: dict, column: str, x: float, y: float, cell_width: float, row_height: float, center: float, symbol_size: float, text: dict) -> None:
    status = status_for(row, column)
    if status == "pass":
        fill, stroke, symbol, label = "#dff7e8", "#229d64", "✓", text["pass"]
    elif status == "fail":
        fill, stroke, symbol, label = "#ffe0e5", "#c83246", "×", text["fail"]
    else:
        fill, stroke, symbol, label = "#e9edf3", "#aeb6c2", "·", text["skip"]
    parts.append(f'<rect x="{x}" y="{y + 2}" width="{cell_width}" height="{row_height - 4}" rx="4" fill="{fill}" stroke="{stroke}"/>')
    parts.append(
        f'<text class="celltext" x="{x + cell_width / 2}" y="{center}" font-size="{symbol_size}" fill="{stroke}"><title>{esc(row["id"])} — {esc(column)}: {esc(label)}</title>{symbol}</text>'
    )


def java_version(raw: object) -> str:
    match = re.search(r"(\d+(?:\.\d+)+)", str(raw))
    return f"Java {match.group(1)}" if match else "Java ?"


def evidence_text(evidence: dict, text: dict) -> tuple[str, str]:
    full = evidence["pipeline_summary"]["full_pipeline"]
    summary = text["summary"].format(
        invalid=full["invalid_accepted"],
        invalid_total=full["invalid_total"],
        valid=full["valid_accepted"],
        valid_total=full["valid_total"],
    )
    versions = evidence["methodology"]["versions"]
    footer = text["footer"].format(
        date=evidence["generated_at"][:10],
        python=f"Python {versions.get('python', '?')}",
        node=f"Node {versions.get('nodejs', '?')}",
        java=java_version(versions.get("java", "?")),
    )
    return summary, footer


def append_legend(parts: list[str], margin: int, legend_y: int, summary: str, footer: str, text: dict, desktop: bool) -> None:
    legend = [
        ("#dff7e8", "#229d64", text["pass"]),
        ("#ffe0e5", "#c83246", text["fail"]),
        ("#e9edf3", "#aeb6c2", text["skip"]),
    ]
    x = margin
    for fill, stroke, label in legend:
        parts.append(f'<rect x="{x}" y="{legend_y - 12}" width="18" height="14" rx="3" fill="{fill}" stroke="{stroke}"/>')
        parts.append(f'<text class="legend" x="{x + 24}" y="{legend_y}" font-size="11">{esc(label)}</text>')
        x += 180 if desktop else 116
    parts.append(f'<text x="{margin}" y="{legend_y + (26 if desktop else 28)}" font-size="{12 if desktop else 11}" font-weight="650">{esc(summary)}</text>')
    parts.append(f'<text class="small" x="{margin}" y="{legend_y + (48 if desktop else 50)}" font-size="10">{esc(footer)}</text>')


def render_mobile(evidence: dict, lang: str) -> str:
    rows = evidence["rows"]
    text = TEXT[lang]
    width = 380
    margin = 12
    label_width = 120
    cell_width = 44
    gap = 3
    row_height = 22
    title_size = 20
    subtitle_size = 10
    header_size = 11
    row_size = 12
    symbol_size = 13
    panel_column_sets = [LAYER_COLUMNS[:5], LAYER_COLUMNS[5:]]

    first_panel_top = 112
    panel_gap = 58
    panel_rows_height = len(rows) * row_height
    second_panel_top = first_panel_top + panel_rows_height + panel_gap
    legend_y = second_panel_top + panel_rows_height + 36
    footer_y = legend_y + 50
    height = footer_y + 34

    parts = svg_header(width, height, text, len(rows))
    parts.extend(
        [
            f'<text class="title" x="{margin}" y="28" font-size="{title_size}">{esc(text["mobile_title"])}</text>',
            f'<text class="subtitle" x="{margin}" y="49" font-size="{subtitle_size}">{esc(text["mobile_subtitle"].format(count=len(rows)))}</text>',
            f'<text class="subtitle" x="{margin}" y="67" font-size="{subtitle_size}">{esc(text["mobile_note"])}</text>',
        ]
    )

    x0 = margin + label_width + 10
    for panel_index, columns in enumerate(panel_column_sets):
        panel_top = first_panel_top if panel_index == 0 else second_panel_top
        caption_y = panel_top - 28
        header_y = panel_top - 9
        parts.append(f'<text x="{margin}" y="{caption_y}" font-size="12" font-weight="650" fill="#3d495c">{esc(MOBILE_PANELS[lang][panel_index])}</text>')
        for column_index, (key, _labels) in enumerate(columns):
            x = x0 + column_index * (cell_width + gap)
            parts.append(
                f'<text class="header" x="{x + cell_width / 2}" y="{header_y}" font-size="{header_size}" text-anchor="middle">{esc(MOBILE_HEADERS[lang][key])}</text>'
            )
        for row_index, row in enumerate(rows):
            y = panel_top + row_index * row_height
            center = y + row_height / 2 + 4
            row_label = MOBILE_ROW_LABELS.get(row["id"], trim(row["id"], 18))
            if row_index % 2 == 0:
                parts.append(f'<rect x="2" y="{y}" width="{width - 4}" height="{row_height}" fill="#f7f9fc"/>')
            parts.append(f'<text class="row" x="{margin}" y="{center}" font-size="{row_size}"><title>{esc(row["id"])}</title>{esc(row_label)}</text>')
            for column_index, (column, _labels) in enumerate(columns):
                x = x0 + column_index * (cell_width + gap)
                svg_cell(parts, row, column, x, y, cell_width, row_height, center, symbol_size, text)

    summary, footer = evidence_text(evidence, text)
    versions = evidence["methodology"]["versions"]
    measured = text["mobile_footer_measured"].format(
        date=evidence["generated_at"][:10],
        python=f"Python {versions.get('python', '?')}",
    )
    runtimes = text["mobile_footer_runtimes"].format(
        node=f"Node {versions.get('nodejs', '?')}",
        java=java_version(versions.get("java", "?")),
    )
    append_legend(parts, margin, legend_y, summary, measured, text, desktop=False)
    parts.append(f'<text class="small" x="{margin}" y="{footer_y + 16}" font-size="10">{esc(runtimes)}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_desktop(evidence: dict, lang: str) -> str:
    rows = evidence["rows"]
    text = TEXT[lang]
    width = 1200
    margin = 40
    label_width = 240
    cell_width = 88
    gap = 4
    row_height = 24
    title_size = 28
    subtitle_size = 14
    header_size = 11
    row_size = 11
    symbol_size = 14

    top = 96
    matrix_height = len(rows) * row_height
    legend_y = top + matrix_height + 34
    footer_y = legend_y + 48
    height = footer_y + 34

    parts = svg_header(width, height, text, len(rows))
    parts.extend(
        [
            f'<text class="title" x="{margin}" y="34" font-size="{title_size}">{esc(text["title"])}</text>',
            f'<text class="subtitle" x="{margin}" y="58" font-size="{subtitle_size}">{esc(text["subtitle"].format(count=len(rows)))}</text>',
        ]
    )

    x0 = margin + label_width + 12
    for index, (key, labels) in enumerate(LAYER_COLUMNS):
        x = x0 + index * (cell_width + gap)
        parts.append(
            f'<text class="header" x="{x + cell_width / 2}" y="{top - 12}" font-size="{header_size}" text-anchor="middle">{esc(labels[lang])}</text>'
        )

    for row_index, row in enumerate(rows):
        y = top + row_index * row_height
        center = y + row_height / 2 + 5
        row_label = trim(row["id"], 32)
        if row_index % 2 == 0:
            parts.append(f'<rect x="{margin - 8}" y="{y}" width="{width - 2 * margin + 16}" height="{row_height}" fill="#f7f9fc"/>')
        parts.append(f'<text class="row" x="{margin}" y="{center}" font-size="{row_size}"><title>{esc(row["id"])}</title>{esc(row_label)}</text>')
        for column_index, (column, _labels) in enumerate(LAYER_COLUMNS):
            x = x0 + column_index * (cell_width + gap)
            svg_cell(parts, row, column, x, y, cell_width, row_height, center, symbol_size, text)

    summary, footer = evidence_text(evidence, text)
    append_legend(parts, margin, legend_y, summary, footer, text, desktop=True)
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render(evidence: dict, lang: str, mobile: bool) -> str:
    if mobile:
        return render_mobile(evidence, lang)
    return render_desktop(evidence, lang)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    evidence = json.loads(args.evidence.read_text(encoding="utf-8"))
    args.out.mkdir(parents=True, exist_ok=True)

    outputs = {
        "upload-validation-bypass-matrix.svg": render(evidence, "en", mobile=False),
        "upload-validation-bypass-matrix-mobile.svg": render(evidence, "en", mobile=True),
        "upload-validation-bypass-matrix.es.svg": render(evidence, "es", mobile=False),
        "upload-validation-bypass-matrix-mobile.es.svg": render(evidence, "es", mobile=True),
    }
    for filename, content in outputs.items():
        (args.out / filename).write_text(content, encoding="utf-8")
    print(f"rendered {len(outputs)} matrix SVGs in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
