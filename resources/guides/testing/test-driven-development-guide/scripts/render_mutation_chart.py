"""Render the mutation-testing summary as EN/ES desktop and mobile SVGs."""

from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "mutation-summary.json"
RESULTS = ROOT / "results"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
CARD = "#f7f9fc"
KILLED = "#0f766e"
SURVIVED = "#d97706"

LABELS = {
    "en": {
        "title": "Where the two mutants survived",
        "subtitle": "44 Stryker mutants by operator · each square is one mutant",
        "killed": "killed",
        "survived": "survived",
        "note": "Both survivors sit in equality checks: zero price and zero quantity are unspecified business rules.",
        "footer": "Stryker 10.1.1 · Vitest suite · measured {date}",
        "score": "42 killed · 2 survived · mutation score 95.45",
    },
    "es": {
        "title": "Dónde sobrevivieron los dos mutantes",
        "subtitle": "44 mutantes de Stryker por operador · cada cuadrado es un mutante",
        "killed": "eliminados",
        "survived": "supervivientes",
        "note": "Los dos supervivientes están en comparaciones de igualdad: precio cero y cantidad cero son reglas de negocio sin especificar.",
        "footer": "Stryker 10.1.1 · suite de Vitest · medido el {date}",
        "score": "42 eliminados · 2 supervivientes · mutation score 95,45",
    },
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def text(x: float, y: float, value: object, size: float = 12, weight: int = 400, fill: str = INK, anchor: str = "start") -> str:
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


def count_label(row: dict, lang: str) -> str:
    labels = LABELS[lang]
    killed_label = labels["killed"]
    survived_label = labels["survived"]
    if lang == "es":
        if row["killed"] == 1:
            killed_label = "eliminado"
        if row["survived"] == 1:
            survived_label = "superviviente"
    if row["survived"]:
        return f"{row['killed']} {killed_label} · {row['survived']} {survived_label}"
    return f"{row['killed']} {killed_label}"


def render(rows: list[dict], lang: str, mobile: bool, measured_date: str) -> str:
    labels = {**LABELS[lang], "footer": LABELS[lang]["footer"].format(date=measured_date)}
    width = 390 if mobile else 780
    height = 600 if mobile else 525
    tile = 13 if mobile else 18
    gap = 3 if mobile else 5
    tile_x = 24 if mobile else 210
    row_gap = 34 if mobile else 32
    first_y = 148 if mobile else 112

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(labels["title"])}</title>',
        f'<desc id="desc">{esc(labels["subtitle"])}</desc>',
        f'<rect width="{width}" height="{height}" rx="16" fill="#ffffff"/>',
        text(24, 36, labels["title"], 17 if mobile else 20, 780),
    ]

    subtitle_lines = wrap_text(labels["subtitle"], 43 if mobile else 82)
    for index, line in enumerate(subtitle_lines):
        parts.append(text(24, 58 + index * 16, line, 12.8 if mobile else 12.5, 450, MUTED))

    legend_y = 102 if mobile else 82
    parts.append(f'<rect x="24" y="{legend_y - 10}" width="14" height="14" rx="3" fill="{KILLED}"/>')
    parts.append(text(44, legend_y + 2, labels["killed"], 12.5 if mobile else 11.8, 560, MUTED))
    legend_x = 112 if mobile else 108
    parts.append(f'<rect x="{legend_x}" y="{legend_y - 10}" width="14" height="14" rx="3" fill="{SURVIVED}"/>')
    parts.append(text(legend_x + 20, legend_y + 2, labels["survived"], 12.5 if mobile else 11.8, 560, MUTED))
    score_x = width - 24
    score_y = 126 if mobile else legend_y + 2
    score_label = labels["score"]
    if mobile:
        total_killed = sum(row["killed"] for row in rows)
        total_survived = sum(row["survived"] for row in rows)
        score_label = f"{total_killed} {labels['killed']} · {total_survived} {labels['survived']}"
    parts.append(text(score_x, score_y, score_label, 12.5 if mobile else 11.8, 700, INK, "end"))

    for index, row in enumerate(rows):
        base_y = first_y + index * row_gap
        if mobile:
            parts.append(text(24, base_y, row["mutator"], 12.6, 700))
            parts.append(text(width - 24, base_y, count_label(row, lang), 11.8, 560, MUTED, "end"))
            square_y = base_y + 8
        else:
            parts.append(text(194, base_y + tile / 2 + 4, row["mutator"], 12, 700, INK, "end"))
            parts.append(text(width - 24, base_y + tile / 2 + 4, count_label(row, lang), 11.8, 560, MUTED, "end"))
            square_y = base_y

        x = tile_x
        for _ in range(row["killed"]):
            parts.append(f'<rect x="{x}" y="{square_y}" width="{tile}" height="{tile}" rx="3" fill="{KILLED}"/>')
            x += tile + gap
        for _ in range(row["survived"]):
            parts.append(f'<rect x="{x}" y="{square_y}" width="{tile}" height="{tile}" rx="3" fill="{SURVIVED}" stroke="#9a5204" stroke-width="1.4"/>')
            x += tile + gap

    note_y = first_y + row_gap * len(rows) + (14 if mobile else 16)
    note_lines = wrap_text(labels["note"], 46 if mobile else 86)
    box_height = 38 + len(note_lines) * 16
    parts.append(f'<rect x="20" y="{note_y - 22}" width="{width - 40}" height="{box_height}" rx="10" fill="{CARD}" stroke="{GRID}"/>')
    for index, line in enumerate(note_lines):
        parts.append(text(32, note_y + index * 16, line, 12.6 if mobile else 11.5, 500, MUTED))
    parts.append(text(width / 2, height - 14, labels["footer"], 11.2, 450, MUTED, "middle"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> int:
    payload = json.loads(DATA.read_text(encoding="utf-8"))
    rows = payload["by_mutator"]
    measured_date = payload["methodology"]["date"]
    RESULTS.mkdir(exist_ok=True)
    for lang in ["en", "es"]:
        suffix = ".es" if lang == "es" else ""
        (RESULTS / f"tdd-mutation-map{suffix}.svg").write_text(render(rows, lang, False, measured_date), encoding="utf-8", newline="\n")
        (RESULTS / f"tdd-mutation-map-mobile{suffix}.svg").write_text(render(rows, lang, True, measured_date), encoding="utf-8", newline="\n")
    print("rendered 4 mutation SVG files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
