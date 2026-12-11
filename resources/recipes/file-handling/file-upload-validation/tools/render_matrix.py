#!/usr/bin/env python3
"""Render the measured upload-validation matrix as localized SVG assets."""

from __future__ import annotations

import argparse
import html
import json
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
        "mobile_note": "Compact mobile rendering of the same measured matrix",
    },
    "es": {
        "title": "Matriz adversarial de validación de subidas",
        "subtitle": "{count} fixtures · misma decisión de aceptar/rechazar en Python, Node.js y Java",
        "pass": "pasa",
        "fail": "rechaza",
        "skip": "no llega / no aplica",
        "summary": "Pipeline completa: {invalid}/{invalid_total} inválidos aceptados · {valid}/{valid_total} válidos aceptados",
        "footer": "Medido el {date} · {python} · {node} · {java}",
        "mobile_note": "Versión móvil compacta de la misma matriz medida",
    },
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


def render(evidence: dict, lang: str, mobile: bool) -> str:
    rows = evidence["rows"]
    text = TEXT[lang]
    if mobile:
        width = 600
        margin = 20
        label_width = 145
        cell_width = 42
        gap = 3
        row_height = 22
        title_size = 21
        subtitle_size = 11
        header_size = 9
        row_size = 9
        symbol_size = 11
    else:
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

    columns_width = len(LAYER_COLUMNS) * cell_width + (len(LAYER_COLUMNS) - 1) * gap
    top = 96 if not mobile else 104
    matrix_height = len(rows) * row_height
    legend_y = top + matrix_height + 34
    footer_y = legend_y + 48
    height = footer_y + 34

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(text["title"])}</title>',
        f'<desc id="desc">{esc(text["subtitle"].format(count=len(rows)))}</desc>',
        "<style>",
        "text{font-family:Inter,Segoe UI,Arial,sans-serif;fill:#172033}.title{font-weight:700}.subtitle{fill:#526071}.header{font-weight:650;fill:#4b5568}.row{fill:#2f3a4d}.small{fill:#626d80}.celltext{font-weight:700;text-anchor:middle}.legend{font-size:11px;fill:#4b5568}",
        "</style>",
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        f'<text class="title" x="{margin}" y="34" font-size="{title_size}">{esc(text["title"])}</text>',
        f'<text class="subtitle" x="{margin}" y="58" font-size="{subtitle_size}">{esc(text["subtitle"].format(count=len(rows)))}</text>',
    ]
    if mobile:
        parts.append(f'<text class="subtitle" x="{margin}" y="76" font-size="10">{esc(text["mobile_note"])}</text>')

    x0 = margin + label_width + 12
    for index, (key, labels) in enumerate(LAYER_COLUMNS):
        x = x0 + index * (cell_width + gap)
        parts.append(
            f'<text class="header" x="{x + cell_width / 2}" y="{top - 12}" font-size="{header_size}" text-anchor="middle">{esc(labels[lang])}</text>'
        )

    for row_index, row in enumerate(rows):
        y = top + row_index * row_height
        center = y + row_height / 2 + (4 if mobile else 5)
        row_label = trim(row["id"], 22 if mobile else 32)
        if row_index % 2 == 0:
            parts.append(f'<rect x="{margin - 8}" y="{y}" width="{width - 2 * margin + 16}" height="{row_height}" fill="#f7f9fc"/>')
        parts.append(f'<text class="row" x="{margin}" y="{center}" font-size="{row_size}"><title>{esc(row["id"])}</title>{esc(row_label)}</text>')
        for column_index, (column, _labels) in enumerate(LAYER_COLUMNS):
            status = status_for(row, column)
            x = x0 + column_index * (cell_width + gap)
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
        java=versions.get("java", "Java ?").replace("openjdk version", "Java").replace('"', ""),
    )

    legend = [
        ("#dff7e8", "#229d64", text["pass"]),
        ("#ffe0e5", "#c83246", text["fail"]),
        ("#e9edf3", "#aeb6c2", text["skip"]),
    ]
    x = margin
    for fill, stroke, label in legend:
        parts.append(f'<rect x="{x}" y="{legend_y - 12}" width="18" height="14" rx="3" fill="{fill}" stroke="{stroke}"/>')
        parts.append(f'<text class="legend" x="{x + 24}" y="{legend_y}" font-size="11">{esc(label)}</text>')
        x += 118 if mobile else 180
    parts.append(f'<text x="{margin}" y="{legend_y + 26}" font-size="12" font-weight="650">{esc(summary)}</text>')
    parts.append(f'<text class="small" x="{margin}" y="{footer_y}" font-size="10">{esc(footer)}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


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
