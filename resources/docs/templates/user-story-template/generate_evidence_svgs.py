#!/usr/bin/env python3
"""Generate the article evidence SVGs from the public user-story dataset."""

from __future__ import annotations

import argparse
import csv
import html
import json
from pathlib import Path

FIELDS = [
    ("scope_boundary_present", "No explicit scope boundary", "Sin límite de alcance explícito", "Scope boundary", "Límite de alcance"),
    ("negative_or_edge_path_present", "No failure, permission, or edge path", "Sin camino negativo, de fallo o borde", "Negative/edge path", "Camino negativo/borde"),
    ("nonfunctional_constraint_addressed", "No relevant constraint or explicit none", "Sin restricción ni ausencia explícita", "Non-functional constraint", "Restricción no funcional"),
    ("criterion_is_testable", "No observable or measurable criterion", "Sin criterio observable o medible", "Testable criterion", "Criterio testeable"),
    ("confirmation_present", "No acceptance criteria detected", "Sin criterios de aceptación detectados", "Acceptance criteria", "Criterios de aceptación"),
    ("placeholders_replaced", "Unresolved template placeholders", "Placeholders de plantilla sin resolver", "Placeholders remain", "Placeholders sin resolver"),
    ("implementation_details_stay_out", "Implementation detail in the statement", "Implementación dentro del enunciado", "Implementation in statement", "Implementación en el enunciado"),
]

TEXT = {
    "en": {
        "title": "What public user stories leave out",
        "title_mobile": ["What public user stories", "leave out"],
        "subtitle": [
            "Failure rates across 40 public GitHub issues using a user-story format: 10 per repository, evenly spaced within fixed creation windows.",
            "Repositories: 18F/cic-site, 18F/dol-whd-14c, mdn/sprints, and alphagov/govuk-infrastructure.",
        ],
        "subtitle_mobile": [
            "Failure rates across 40 public GitHub issues",
            "using a user-story format: 10 per repository,",
            "evenly spaced within fixed creation windows.",
        ],
        "note": "The canonical three lines are usually present. Scope and edge paths are the consistent gaps; testability is inconsistent.",
        "note_mobile": ["The canonical three lines are usually present.", "Scope and edge paths are the consistent gaps."],
        "source": "Source: public-user-stories.csv; heuristic detection; extracted {date}",
        "source_mobile": "Source: public-user-stories.csv; heuristic; {date}",
        "legend": "Share of sampled stories missing the field",
    },
    "es": {
        "title": "Lo que las historias públicas de usuario omiten",
        "title_mobile": ["Lo que las historias públicas", "de usuario omiten"],
        "subtitle": [
            "Tasas de ausencia en 40 issues públicos de GitHub con formato de historia de usuario: 10 por repositorio, espaciados uniformemente dentro de ventanas fijas.",
            "Repositorios: 18F/cic-site, 18F/dol-whd-14c, mdn/sprints y alphagov/govuk-infrastructure.",
        ],
        "subtitle_mobile": [
            "Tasas de ausencia en 40 issues públicos de GitHub",
            "con formato de historia de usuario: 10 por repo,",
            "espaciados uniformemente dentro de ventanas fijas.",
        ],
        "note": "Las tres líneas canónicas suelen estar presentes. Alcance y caminos de borde son las ausencias consistentes; la testabilidad varía.",
        "note_mobile": ["Las tres líneas canónicas suelen aparecer.", "Alcance y caminos de borde son las brechas constantes."],
        "source": "Fuente: public-user-stories.csv; detección heurística; extracción: {date}",
        "source_mobile": "Fuente: public-user-stories.csv; heurística; {date}",
        "legend": "Porcentaje de historias de la muestra sin el campo",
    },
}


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def missing_rates(rows: list[dict[str, str]]) -> dict[str, float]:
    rates: dict[str, float] = {}
    for key, *_ in FIELDS:
        rates[key] = 1 - sum(row[key] == "True" for row in rows) / len(rows)
    return rates


def format_percentage(rate: float, lang: str) -> str:
    value = rate * 100
    if abs(value - round(value)) < 0.000001:
        text = str(round(value))
    else:
        text = f"{value:.1f}"
    if lang == "es":
        text = text.replace(".", ",")
    return f"{text}%"


def mobile_source_lines(source: str) -> list[str]:
    if ";" not in source:
        return [source, ""]
    first, rest = source.split(";", 1)
    return [first.strip(), rest.strip()]


def svg_text(x: float, y: float, text: str, size: int, fill: str, weight: int = 400) -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" font-family="Inter,Arial,sans-serif" font-size="{size}" font-weight="{weight}" fill="{fill}">{esc(text)}</text>'


def evidence_svg(rows: list[dict[str, str]], extracted_at: str, lang: str, mobile: bool) -> str:
    rates = missing_rates(rows)
    t = TEXT[lang]
    if mobile:
        width, height = 430, 740
        left, max_bar, row_gap = 24, 280, 68
        title_size, subtitle_size, label_size = 24, 14, 15
    else:
        width, height = 1120, 650
        left, max_bar, row_gap = 360, 610, 58
        title_size, subtitle_size, label_size = 22, 15, 16

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(t["title"])}</title>',
        f'<desc id="desc">{esc(" ".join(t["subtitle"]) + " " + t["note"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]

    if mobile:
        for index, line in enumerate(t["title_mobile"]):
            parts.append(svg_text(24, 32 + index * 22, line, title_size, "#172554", 700))
        for index, line in enumerate(t["subtitle_mobile"]):
            parts.append(svg_text(24, 82 + index * 16, line, subtitle_size, "#475569"))
        chart_start = 188
    else:
        parts.append(svg_text(24, 34, t["title"], title_size, "#172554", 700))
        for index, line in enumerate(t["subtitle"]):
            parts.append(svg_text(24, 59 + index * 18, line, subtitle_size, "#475569"))
        chart_start = 150

    parts.append(svg_text(24, chart_start - 38, t["legend"], 14 if mobile else 15, "#64748b", 600))
    for index, (key, en_label, es_label, short_en, short_es) in enumerate(FIELDS):
        y = chart_start + index * row_gap
        label = short_es if lang == "es" else short_en
        full_label = es_label if lang == "es" else en_label
        rate = rates[key]
        pct = format_percentage(rate, lang)
        color = "#b91c1c" if rate >= 0.7 else "#d97706" if rate >= 0.4 else "#2563eb"
        if index % 2 == 0:
            parts.append(f'<rect x="10" y="{y - 24}" width="{width - 20}" height="{row_gap - 8}" rx="5" fill="#f8fafc"/>')
        if mobile:
            parts.append(svg_text(left, y, label, label_size, "#0f172a", 700))
            bar_y = y + 10
            bar_x = 24
        else:
            parts.append(svg_text(24, y + 8, label, label_size, "#0f172a", 700))
            parts.append(svg_text(24, y + 25, full_label, 15, "#64748b"))
            bar_y = y - 3
            bar_x = left
        bar_width = max(2, rate * max_bar)
        parts.append(f'<rect x="{bar_x}" y="{bar_y}" width="{max_bar}" height="18" rx="4" fill="#e2e8f0"/>')
        parts.append(f'<rect x="{bar_x}" y="{bar_y}" width="{bar_width:.1f}" height="18" rx="4" fill="{color}"/>')
        parts.append(svg_text(bar_x + max_bar + 10, bar_y + 14, pct, 14 if mobile else 16, "#334155", 700))

    footer_y = height - (72 if mobile else 48)
    if mobile:
        for index, line in enumerate(t["note_mobile"]):
            parts.append(svg_text(24, footer_y + index * 15, line, 14, "#475569", 600))
        source_lines = mobile_source_lines(t["source_mobile"].format(date=extracted_at))
        parts.append(svg_text(24, height - 30, source_lines[0], 14, "#64748b"))
        parts.append(svg_text(24, height - 12, source_lines[1], 14, "#64748b"))
    else:
        parts.append(svg_text(24, footer_y, t["note"], 15, "#475569", 600))
        parts.append(svg_text(24, height - 14, t["source"].format(date=extracted_at), 15, "#64748b"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate evidence SVGs for the user-story template article.")
    parser.add_argument("--dataset", type=Path, default=Path("dataset/public-user-stories.csv"))
    parser.add_argument("--summary", type=Path, default=Path("dataset/summary.json"))
    parser.add_argument("--output-dir", type=Path, default=Path("out"))
    args = parser.parse_args()

    rows = read_rows(args.dataset)
    summary = json.loads(args.summary.read_text(encoding="utf-8"))
    extracted_at = summary.get("extracted_at", "unknown")
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for lang in ["en", "es"]:
        for mobile in [False, True]:
            suffix = ".es" if lang == "es" else ""
            mobile_part = "-mobile" if mobile else ""
            name = f"user-story-corpus-failures{mobile_part}{suffix}.svg"
            (args.output_dir / name).write_text(evidence_svg(rows, extracted_at, lang, mobile), encoding="utf-8")
            print(f"wrote {args.output_dir / name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
