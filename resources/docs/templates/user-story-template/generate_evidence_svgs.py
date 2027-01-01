#!/usr/bin/env python3
"""Generate the article evidence SVGs from the public user-story dataset."""

from __future__ import annotations

import argparse
import csv
import html
import json
from pathlib import Path
from statistics import median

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

SCORE_TEXT = {
    "en": {
        "title": "Few public stories reached readiness",
        "title_mobile": ["Few public stories", "reached readiness"],
        "subtitle": "Structural lint score across the same 40 public issues. Each point is one issue; diamonds show repository means; the dashed line is the 8/10 passing threshold.",
        "subtitle_mobile": [
            "Structural lint score across the same 40 public issues.",
            "Each point is one issue; diamonds show repository means.",
        ],
        "threshold": "passing threshold: 8/10",
        "axis": "story_lint structural score",
        "mean": "mean {value}",
        "note": "Median 6/10; 5 of 40 passed the full lint check. No story reached 10/10. This is a structural heuristic, not a quality ranking.",
        "note_mobile": ["Median 6/10; 5 of 40 passed the full check.", "No story reached 10/10."],
        "source": "Source: story_score in public-user-stories.csv; extracted {date}",
        "source_mobile": "Source: public-user-stories.csv; {date}",
    },
    "es": {
        "title": "Pocas historias públicas llegaban preparadas",
        "title_mobile": ["Pocas historias públicas", "llegaban preparadas"],
        "subtitle": "Puntuación estructural del linter sobre las mismas 40 issues públicos. Cada punto es una issue; los diamantes marcan medias por repositorio; la línea discontinua es el umbral de 8/10.",
        "subtitle_mobile": [
            "Puntuación estructural del linter sobre las mismas 40 issues.",
            "Cada punto es una issue; los diamantes marcan medias.",
        ],
        "threshold": "umbral de aprobado: 8/10",
        "axis": "puntuación estructural de story_lint",
        "mean": "media {value}",
        "note": "Mediana 6/10; 5 de 40 superaron la validación completa del linter. Ninguna llegó a 10/10. Es una heurística estructural, no un ranking de calidad.",
        "note_mobile": ["Mediana 6/10; 5 de 40 superaron la validación completa.", "Ninguna llegó a 10/10."],
        "source": "Fuente: story_score en public-user-stories.csv; extracción: {date}",
        "source_mobile": "Fuente: public-user-stories.csv; {date}",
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


def wrap_text(text: str, width: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and len(candidate) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def score_summary(rows: list[dict[str, str]]) -> dict[str, object]:
    repo_order = [
        ("18F/cic-site", "cic-site"),
        ("18F/dol-whd-14c", "dol-whd-14c"),
        ("mdn/sprints", "mdn/sprints"),
        ("alphagov/govuk-infrastructure", "govuk-infra"),
    ]
    repos = []
    for repo, short in repo_order:
        subset = [row for row in rows if row["repo"] == repo]
        entries = [
            {"score": int(row["story_score"]), "placeholders": row["placeholders_replaced"] == "True"}
            for row in subset
        ]
        scores = [entry["score"] for entry in entries]
        repos.append(
            {
                "repo": repo,
                "short": short,
                "entries": entries,
                "mean": sum(scores) / len(scores),
                "median": median(scores),
            }
        )
    all_rows = rows
    return {
        "repos": repos,
        "median": median(int(row["story_score"]) for row in all_rows),
        "passing": sum(
            int(row["story_score"]) >= 8 and row["placeholders_replaced"] == "True"
            for row in all_rows
        ),
        "maximum": max(int(row["story_score"]) for row in all_rows),
        "total": len(all_rows),
    }


def vertical_offsets(count: int, step: float) -> list[float]:
    if count <= 1:
        return [0.0]
    start = -step * (count - 1) / 2
    return [start + index * step for index in range(count)]


def readiness_score_svg(rows: list[dict[str, str]], extracted_at: str, lang: str, mobile: bool) -> str:
    data = score_summary(rows)
    t = SCORE_TEXT[lang]
    if mobile:
        width, height = 430, 720
        plot_left, plot_right = 104, 382
        chart_top, row_gap = 216, 91
        point_radius, jitter_step = 5, 9
        label_size, small_size = 14, 14
    else:
        width, height = 1120, 600
        plot_left, plot_right = 304, 1018
        chart_top, row_gap = 176, 80
        point_radius, jitter_step = 6, 11
        label_size, small_size = 15, 14

    def x_for(score: float) -> float:
        return plot_left + (score / 10) * (plot_right - plot_left)

    def fmt(value: float) -> str:
        text = f"{value:.1f}".rstrip("0").rstrip(".")
        return text.replace(".", ",") if lang == "es" else text

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(t["title"])}</title>',
        f'<desc id="desc">{esc(t["subtitle"] + " " + t["note"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]

    if mobile:
        for index, line in enumerate(t["title_mobile"]):
            parts.append(svg_text(22, 32 + index * 22, line, 23, "#172554", 700))
        for index, line in enumerate(t["subtitle_mobile"]):
            parts.append(svg_text(22, 82 + index * 16, line, small_size, "#475569"))
        legend_y = 145
    else:
        parts.append(svg_text(24, 34, t["title"], 22, "#172554", 700))
        for index, line in enumerate(wrap_text(t["subtitle"], 118)):
            parts.append(svg_text(24, 59 + index * 18, line, 15, "#475569"))
        legend_y = 126

    threshold_x = x_for(8)
    legend_x = 22 if mobile else threshold_x
    parts.append(f'<line x1="{legend_x:.1f}" y1="{legend_y - 5}" x2="{legend_x + 28:.1f}" y2="{legend_y - 5}" stroke="#b91c1c" stroke-width="2" stroke-dasharray="5 4"/>')
    parts.append(svg_text(legend_x + 36, legend_y, t["threshold"], small_size, "#b91c1c", 700))

    axis_bottom = chart_top + row_gap * 4 - 28
    for tick in range(0, 11, 2):
        x = x_for(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{chart_top - 30}" x2="{x:.1f}" y2="{axis_bottom}" stroke="#e2e8f0" stroke-width="1"/>')
        parts.append(svg_text(x - (4 if tick < 10 else 8), axis_bottom + 22, str(tick), small_size, "#64748b"))
    parts.append(svg_text((plot_left + plot_right) / 2 - (58 if lang == "en" else 82), axis_bottom + 44, t["axis"], small_size, "#475569", 600))

    for repo_index, repo in enumerate(data["repos"]):
        center_y = chart_top + repo_index * row_gap
        if repo_index % 2 == 0:
            parts.append(f'<rect x="12" y="{center_y - 31}" width="{width - 24}" height="{row_gap - 13}" rx="6" fill="#f8fafc"/>')
        parts.append(svg_text(22, center_y - 4, repo["short"], label_size, "#0f172a", 700))
        parts.append(svg_text(22, center_y + 14, t["mean"].format(value=fmt(repo["mean"])), small_size, "#64748b"))
        grouped: dict[int, list[int]] = {}
        for entry in repo["entries"]:
            grouped.setdefault(entry["score"], []).append(entry)
        for score, entries in sorted(grouped.items()):
            for offset, entry in zip(vertical_offsets(len(entries), jitter_step), entries):
                color = "#2563eb" if score >= 8 and entry["placeholders"] else "#d97706" if score >= 6 else "#dc2626"
                cx = x_for(score)
                cy = center_y + offset
                parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{point_radius}" fill="{color}" fill-opacity="0.88" stroke="#ffffff" stroke-width="1.5"/>')
        mean_x = x_for(repo["mean"])
        diamond = 10 if not mobile else 8
        points = f"{mean_x:.1f},{center_y - diamond} {mean_x + diamond:.1f},{center_y} {mean_x:.1f},{center_y + diamond} {mean_x - diamond:.1f},{center_y}"
        parts.append(f'<polygon points="{points}" fill="#172554" stroke="#ffffff" stroke-width="1.5"/>')

    parts.append(f'<line x1="{threshold_x:.1f}" y1="{chart_top - 34}" x2="{threshold_x:.1f}" y2="{axis_bottom}" stroke="#b91c1c" stroke-width="2" stroke-dasharray="5 4"/>')

    footer_y = axis_bottom + (78 if mobile else 70)
    if mobile:
        for index, line in enumerate(t["note_mobile"]):
            parts.append(svg_text(22, footer_y + index * 17, line, small_size, "#475569", 600))
        parts.append(svg_text(22, height - 28, t["source_mobile"].format(date=extracted_at), small_size, "#64748b"))
        parts.append(svg_text(22, height - 11, "structural heuristic, not a quality ranking" if lang == "en" else "heurística estructural, no un ranking de calidad", small_size, "#64748b"))
    else:
        for index, line in enumerate(wrap_text(t["note"], 120)):
            parts.append(svg_text(24, footer_y + index * 17, line, 15, "#475569", 600))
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
            score_name = f"user-story-readiness-scores{mobile_part}{suffix}.svg"
            (args.output_dir / score_name).write_text(readiness_score_svg(rows, extracted_at, lang, mobile), encoding="utf-8")
            print(f"wrote {args.output_dir / score_name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
