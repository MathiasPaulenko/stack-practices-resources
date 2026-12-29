"""Render stratum-level business-oracle detection evidence as localized SVGs."""

import hashlib
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "outputs" / "mutation-matrix.json"
CORPUS = ROOT / "corpus.json"
OUT_JSON = ROOT / "outputs" / "stratum-detection.json"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
CARD = "#f7f9fc"
ZERO = "#eef2f6"
TEAL = (15, 118, 110)
PALE = (232, 243, 240)

STRATA = ["random", "rounding", "status-threshold", "vip-discount-cap", "edge", "boundary-fill"]
MUTATIONS = [
    "rounding-half-even",
    "tax-before-discount",
    "vip-discount-cap-removed",
    "status-threshold-lowered",
    "unknown-customer-copy",
]

TEXT = {
    "en": {
        "title": "Where boundary inputs earn their keep",
        "subtitle": "Business-oracle detections inside each corpus stratum",
        "legend": "darker = larger share of that stratum",
        "note": "Read each cell as changed/total within the column. Random inputs catch broad semantic mutations, but deliberate strata concentrate the narrow ones; validation copy still has only one representative input.",
        "footer": "Golden-master mutation lab · measured {date}",
        "strata": {
            "random": "Random",
            "rounding": "Rounding",
            "status-threshold": "Status",
            "vip-discount-cap": "VIP cap",
            "edge": "Edge",
            "boundary-fill": "Fill",
        },
        "strata_full": {
            "random": "seeded random",
            "rounding": "rounding",
            "status-threshold": "status threshold",
            "vip-discount-cap": "VIP discount cap",
            "edge": "validation/edge",
            "boundary-fill": "boundary fill",
        },
        "mutations": {
            "rounding-half-even": "Half-even rounding",
            "tax-before-discount": "Tax before discount",
            "vip-discount-cap-removed": "VIP cap removed",
            "status-threshold-lowered": "Lower review threshold",
            "unknown-customer-copy": "Validation copy",
        },
    },
    "es": {
        "title": "Dónde rentan los inputs de frontera",
        "subtitle": "Detecciones del oráculo de negocio dentro de cada estrato",
        "legend": "más oscuro = mayor proporción del estrato",
        "note": "Lee cada celda como alterados/total dentro de la columna. Los inputs aleatorios atrapan mutaciones semánticas amplias, pero los estratos deliberados concentran las estrechas; el texto de validación sigue teniendo un solo input representativo.",
        "footer": "Laboratorio de mutaciones golden master · medido el {date}",
        "strata": {
            "random": "Aleatorio",
            "rounding": "Redondeo",
            "status-threshold": "Estado",
            "vip-discount-cap": "VIP",
            "edge": "Borde",
            "boundary-fill": "Relleno",
        },
        "strata_full": {
            "random": "aleatorio sembrado",
            "rounding": "redondeo",
            "status-threshold": "umbral de estado",
            "vip-discount-cap": "límite de descuento VIP",
            "edge": "validación/borde",
            "boundary-fill": "relleno de frontera",
        },
        "mutations": {
            "rounding-half-even": "Redondeo half-even",
            "tax-before-discount": "Impuesto antes del descuento",
            "vip-discount-cap-removed": "Límite VIP eliminado",
            "status-threshold-lowered": "Umbral de revisión menor",
            "unknown-customer-copy": "Texto de validación",
        },
    },
}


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


def pct_text(value: float, lang: str) -> str:
    rendered = f"{value:.0f}" if abs(value - round(value)) < 0.005 else f"{value:.1f}"
    if lang == "es":
        rendered = rendered.replace(".", ",")
    return rendered + " %"


def color_for(pct: float) -> str:
    if pct <= 0:
        return ZERO
    t = min(pct / 75, 1.0)
    channels = [round(PALE[i] + (TEAL[i] - PALE[i]) * t) for i in range(3)]
    return "#" + "".join(f"{channel:02x}" for channel in channels)


def build_data() -> dict:
    matrix = json.loads(MATRIX.read_text(encoding="utf-8"))
    corpus = json.loads(CORPUS.read_text(encoding="utf-8"))["cases"]
    totals = {stratum: 0 for stratum in STRATA}
    for case in corpus:
        totals[case["stratum"]] += 1

    rows_by_name = {row["mutation"]: row for row in matrix["rows"]}
    rows = []
    for mutation in MUTATIONS:
        source = rows_by_name[mutation]["oracles"]["business"]["changedByStratum"]
        cells = {}
        for stratum in STRATA:
            changed = source.get(stratum, 0)
            total = totals[stratum]
            cells[stratum] = {
                "changed": changed,
                "total": total,
                "pct": round(changed / total * 100, 2),
            }
        rows.append({"mutation": mutation, "cells": cells})

    canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"))
    return {
        "methodology": {
            "measuredAt": matrix["methodology"]["measuredAt"],
            "oracle": "business",
            "unit": "changed cases within each stratum",
            "caseCount": len(corpus),
            "source": "outputs/mutation-matrix.json plus corpus.json stratum totals",
        },
        "strata": [{"id": stratum, "cases": totals[stratum]} for stratum in STRATA],
        "rows": rows,
        "sha256": hashlib.sha256(canonical.encode("utf-8")).hexdigest(),
    }


def render(data: dict, lang: str, mobile: bool) -> str:
    labels = TEXT[lang]
    width = 390 if mobile else 780
    height = 680 if mobile else 584
    grid_left = 112 if mobile else 230
    cell_w = 42 if mobile else 82
    cell_h = 52 if mobile else 54
    row_gap = 62 if mobile else 62
    grid_top = 184 if mobile else 142
    rows = data["rows"]
    strata = data["strata"]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(labels["title"])}</title>',
        f'<desc id="desc">{esc(labels["subtitle"])}</desc>',
        f'<rect width="{width}" height="{height}" rx="16" fill="#ffffff"/>',
        text(24, 36, labels["title"], 17 if mobile else 20, 780),
    ]
    subtitle_lines = wrap_text(labels["subtitle"], 43 if mobile else 82)
    for index, line in enumerate(subtitle_lines):
        parts.append(text(24, 58 + index * 16, line, 12.5, 450, MUTED))

    legend_y = 112 if mobile else 92
    for index in range(5):
        shade = color_for(index * 20)
        x = 24 + index * 24
        parts.append(f'<rect x="{x}" y="{legend_y - 12}" width="22" height="10" rx="2" fill="{shade}"/>')
    parts.append(text(150, legend_y - 3, labels["legend"], 11.5, 520, MUTED))

    for col, stratum_info in enumerate(strata):
        stratum = stratum_info["id"]
        x = grid_left + col * cell_w + cell_w / 2
        name = labels["strata"][stratum]
        if mobile:
            short = {
                "en": {"random": "Rand", "rounding": "Round", "status-threshold": "Stat", "vip-discount-cap": "VIP", "edge": "Edge", "boundary-fill": "Fill"},
                "es": {"random": "Alea", "rounding": "Red.", "status-threshold": "Est.", "vip-discount-cap": "VIP", "edge": "Borde", "boundary-fill": "Rell."},
            }
            name = short[lang][stratum]
        parts.append(text(x, grid_top - 28, name, 10.5, 650, MUTED, "middle"))
        count_label = f"n={stratum_info['cases']}" if mobile else (f"{stratum_info['cases']} cases" if lang == "en" else f"{stratum_info['cases']} casos")
        parts.append(text(x, grid_top - 13, count_label, 10.5, 450, MUTED, "middle"))

    for row_index, row in enumerate(rows):
        y = grid_top + row_index * row_gap
        mutation = row["mutation"]
        row_label = labels["mutations"][mutation]
        label_lines = wrap_text(row_label, 15 if mobile else 28)
        label_y = y + cell_h / 2 - (len(label_lines) - 1) * 6
        for line_index, line in enumerate(label_lines):
            parts.append(text(grid_left - 10, label_y + line_index * 13 + 4, line, 11 if mobile else 12, 700, INK, "end"))
        for col, stratum_info in enumerate(strata):
            stratum = stratum_info["id"]
            cell = row["cells"][stratum]
            x = grid_left + col * cell_w
            fill = color_for(cell["pct"])
            parts.append(
                f'<rect x="{x + 2}" y="{y + 2}" width="{cell_w - 4}" height="{cell_h - 4}" rx="7" fill="{fill}" stroke="{GRID}" stroke-width="1"/>'
            )
            dark_text = cell["pct"] >= 45
            value_fill = "#ffffff" if dark_text else INK
            pct_label = pct_text(cell["pct"], lang)
            count_label = f"{cell['changed']}/{cell['total']}"
            parts.append(text(x + cell_w / 2, y + 22, pct_label, 11 if mobile else 12, 760, value_fill, "middle"))
            secondary = value_fill if dark_text else MUTED
            parts.append(text(x + cell_w / 2, y + 38, count_label, 10.5, 520, secondary, "middle"))

    note_y = grid_top + row_gap * len(rows) + (34 if mobile else 28)
    note_lines = wrap_text(labels["note"], 47 if mobile else 92)
    box_height = 28 + len(note_lines) * 16
    parts.append(f'<rect x="20" y="{note_y - 22}" width="{width - 40}" height="{box_height}" rx="10" fill="{CARD}" stroke="{GRID}"/>')
    for index, line in enumerate(note_lines):
        parts.append(text(32, note_y + index * 16, line, 12 if mobile else 11.5, 500, MUTED))

    footer = labels["footer"].format(date=data["methodology"]["measuredAt"])
    parts.append(text(width / 2, height - 14, footer, 11.2, 450, MUTED, "middle"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> int:
    data = build_data()
    OUT_JSON.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    for lang in ("en", "es"):
        suffix = ".es" if lang == "es" else ""
        (ROOT / "outputs" / f"golden-master-stratum-heatmap{suffix}.svg").write_text(
            render(data, lang, False), encoding="utf-8", newline="\n"
        )
        (ROOT / "outputs" / f"golden-master-stratum-heatmap-mobile{suffix}.svg").write_text(
            render(data, lang, True), encoding="utf-8", newline="\n"
        )
    print("rendered stratum detection JSON and 4 heatmap SVG files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
