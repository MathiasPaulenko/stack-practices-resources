"""Render the oracle sensitivity matrix as localized desktop and mobile SVGs."""

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "outputs" / "mutation-matrix.json"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
CARD = "#f7f9fc"
SCRUBBED = "#0f766e"
BUSINESS = "#d97706"

TEXT = {
    "en": {
        "title": "What each oracle actually detects",
        "subtitle": "Share of 240 fixed corpus cases changed by each mutation",
        "scrubbed": "scrubbed text",
        "business": "business projection",
        "note": "The business projection intentionally ignores line order and numeric formatting. That removes brittle failures, but it also means those two mutants survive when the bytes themselves are part of the contract.",
        "footer": "Golden-master mutation lab · measured {date}",
        "labels": {
            "rounding-half-even": "half-cent rounding",
            "tax-before-discount": "tax before discount",
            "vip-discount-cap-removed": "VIP cap removed",
            "status-threshold-lowered": "lower review threshold",
            "money-format-three-decimals": "three-decimal output",
            "tax-total-line-order-swapped": "tax/total order",
            "unknown-customer-copy": "validation copy",
        },
    },
    "es": {
        "title": "Qué detecta realmente cada oráculo",
        "subtitle": "Porcentaje de los 240 casos fijos alterado por cada mutación",
        "scrubbed": "texto depurado",
        "business": "proyección de negocio",
        "note": "La proyección de negocio ignora a propósito el orden de líneas y el formato numérico. Así elimina fallos frágiles, pero también deja sobrevivir esos dos mutantes cuando los bytes forman parte del contrato.",
        "footer": "Laboratorio de mutaciones golden master · medido el {date}",
        "labels": {
            "rounding-half-even": "redondeo de medio centavo",
            "tax-before-discount": "impuesto antes del descuento",
            "vip-discount-cap-removed": "límite VIP eliminado",
            "status-threshold-lowered": "umbral de revisión menor",
            "money-format-three-decimals": "salida con tres decimales",
            "tax-total-line-order-swapped": "orden tax/total",
            "unknown-customer-copy": "texto de validación",
        },
    },
}

ORDER = [
    "rounding-half-even",
    "tax-before-discount",
    "vip-discount-cap-removed",
    "status-threshold-lowered",
    "money-format-three-decimals",
    "tax-total-line-order-swapped",
    "unknown-customer-copy",
]


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def text(x: float, y: float, value: object, size: float = 12, weight: int = 400,
         fill: str = INK, anchor: str = "start") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="Inter, Arial, sans-serif" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def wrap_text(value: str, width: int) -> list[str]:
    words = value.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) > width and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def pct(value: float, lang: str) -> str:
    rendered = f"{value:.2f}".rstrip("0").rstrip(".")
    if lang == "es":
        return rendered.replace(".", ",") + " %"
    return rendered + "%"


def x_for(value: float, left: float, width: float) -> float:
    return left + width * value / 100


def render(rows: list[dict], lang: str, mobile: bool, measured_at: str) -> str:
    labels = TEXT[lang]
    width = 390 if mobile else 780
    height = 700 if mobile else 500
    chart_left = 54 if mobile else 220
    chart_width = width - chart_left - 34
    first_y = 150 if mobile else 132
    row_gap = 56 if mobile else 37

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(labels["title"])}</title>',
        f'<desc id="desc">{esc(labels["subtitle"])}</desc>',
        f'<rect width="{width}" height="{height}" rx="16" fill="#ffffff"/>',
        text(24, 36, labels["title"], 17 if mobile else 20, 780),
    ]
    for index, line in enumerate(wrap_text(labels["subtitle"], 45 if mobile else 86)):
        parts.append(text(24, 58 + index * 16, line, 12.8 if mobile else 12.5, 450, MUTED))

    legend_y = 94 if mobile else 84
    parts.append(f'<circle cx="30" cy="{legend_y - 4}" r="5" fill="{SCRUBBED}"/>')
    parts.append(text(42, legend_y, labels["scrubbed"], 12, 620, MUTED))
    lx = 150 if mobile else 150
    parts.append(f'<circle cx="{lx}" cy="{legend_y - 4}" r="5" fill="{BUSINESS}"/>')
    parts.append(text(lx + 12, legend_y, labels["business"], 12, 620, MUTED))

    axis_bottom = first_y + row_gap * (len(rows) - 1) + 25
    axis_y = first_y - 24
    for tick in (0, 25, 50, 75, 100):
        x = x_for(tick, chart_left, chart_width)
        parts.append(f'<line x1="{x:.1f}" y1="{axis_y}" x2="{x:.1f}" y2="{axis_bottom}" stroke="{GRID}" stroke-width="1"/>')
        parts.append(text(x, axis_y - 8, f"{tick}%", 10.5, 520, MUTED, "middle"))

    for index, row in enumerate(rows):
        y = first_y + index * row_gap
        mutation = row["mutation"]
        scrubbed = row["oracles"]["scrubbed"]["changedPct"]
        business = row["oracles"]["business"]["changedPct"]
        display = labels["labels"][mutation]
        if mobile:
            parts.append(text(24, y - 13, display, 12.4, 700))
            point_y = y + 12
        else:
            parts.append(text(chart_left - 14, y + 4, display, 12, 700, INK, "end"))
            point_y = y

        sx = x_for(scrubbed, chart_left, chart_width)
        bx = x_for(business, chart_left, chart_width)
        if sx != bx:
            parts.append(f'<line x1="{sx:.1f}" y1="{point_y:.1f}" x2="{bx:.1f}" y2="{point_y:.1f}" stroke="{GRID}" stroke-width="5" stroke-linecap="round"/>')
            parts.append(f'<circle cx="{sx:.1f}" cy="{point_y:.1f}" r="6" fill="{SCRUBBED}"/>')
            parts.append(f'<circle cx="{bx:.1f}" cy="{point_y:.1f}" r="6" fill="{BUSINESS}"/>')
            label = f"{pct(scrubbed, lang)} / {pct(business, lang)}"
            if max(sx, bx) > chart_left + chart_width - 115:
                parts.append(text(max(sx, bx) - 10, point_y + 4, label, 10.8, 560, MUTED, "end"))
            else:
                parts.append(text(max(sx, bx) + 10, point_y + 4, label, 10.8, 560, MUTED))
        else:
            parts.append(f'<circle cx="{sx:.1f}" cy="{point_y - 3:.1f}" r="5.5" fill="{SCRUBBED}"/>')
            parts.append(f'<circle cx="{bx:.1f}" cy="{point_y + 4:.1f}" r="5.5" fill="{BUSINESS}" fill-opacity="0.82"/>')
            parts.append(text(sx + 10, point_y + 4, pct(scrubbed, lang), 10.8, 560, MUTED))

    note_y = first_y + row_gap * len(rows) + (10 if mobile else 18)
    note_lines = wrap_text(labels["note"], 47 if mobile else 90)
    box_height = 28 + len(note_lines) * 16
    parts.append(f'<rect x="20" y="{note_y - 20}" width="{width - 40}" height="{box_height}" rx="10" fill="{CARD}" stroke="{GRID}"/>')
    for index, line in enumerate(note_lines):
        parts.append(text(32, note_y + index * 16, line, 12.2 if mobile else 11.5, 500, MUTED))
    footer = labels["footer"].format(date=measured_at)
    parts.append(text(width / 2, height - 14, footer, 11.2, 450, MUTED, "middle"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> int:
    payload = json.loads(DATA.read_text(encoding="utf-8"))
    rows_by_name = {row["mutation"]: row for row in payload["rows"]}
    rows = [rows_by_name[name] for name in ORDER]
    measured_at = payload["methodology"]["measuredAt"]
    for lang in ("en", "es"):
        suffix = ".es" if lang == "es" else ""
        (ROOT / "outputs" / f"golden-master-oracle-matrix{suffix}.svg").write_text(
            render(rows, lang, False, measured_at), encoding="utf-8", newline="\n"
        )
        (ROOT / "outputs" / f"golden-master-oracle-matrix-mobile{suffix}.svg").write_text(
            render(rows, lang, True, measured_at), encoding="utf-8", newline=chr(10)
        )
    print("rendered 4 oracle chart SVG files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
