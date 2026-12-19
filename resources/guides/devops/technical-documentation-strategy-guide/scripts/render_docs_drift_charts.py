#!/usr/bin/env python3
"""Render the public documentation-drift dataset as deterministic SVG charts."""

from __future__ import annotations

import argparse
import csv
import html
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RESULTS = ROOT / "results"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
CARD = "#f7f9fc"
YES = "#0f766e"
NO = "#e2e8f0"
NO_INK = "#64748b"
IN_TREE = "#2563eb"
LIMITED = "#d97706"
SPLIT = "#7c3aed"

ARCHETYPE_COLORS = {
    "in-tree platform monorepo": IN_TREE,
    "in-tree framework documentation": IN_TREE,
    "in-tree multilingual documentation": IN_TREE,
    "in-tree product monorepo": IN_TREE,
    "limited in-tree documentation": LIMITED,
    "split documentation": SPLIT,
}

LABEL_OFFSETS = {
    "backstage/backstage": (0, 25, "middle"),
    "django/django": (10, 18, "start"),
    "fastapi/fastapi": (-12, -12, "end"),
    "grafana/grafana": (10, 16, "start"),
    "hashicorp/terraform": (9, -8, "start"),
    "kubernetes/kubernetes": (9, 2, "start"),
    "react/react": (8, 19, "start"),
    "microsoft/vscode": (9, -11, "start"),
}

LABELS = {
    "en": {
        "cochange_title": "Documentation drift varies by repository",
        "cochange_subtitle": "Merged code PRs touching non-release documentation versus documentation files unchanged for 180+ days",
        "x_axis": "code PRs touching non-release docs (%)",
        "y_axis": "docs sample unchanged 180+ days (%)",
        "cochange_note": "Eight public repos, one snapshot. Release-note-only touches are excluded; many code changes legitimately need no docs update.",
        "inflation_title": "Raw co-change overstates coupling",
        "inflation_subtitle": "Merged code PRs touching any documentation versus touching only non-release documentation, per repository",
        "inflation_note": "The hollow dot counts every documentation touch; the solid dot excludes release-note-only touches. Where they coincide, nothing was inflated.",
        "raw": "raw co-change",
        "nonrelease": "non-release co-change",
        "inflation_x_axis": "share of merged code PRs (%)",
        "coverage_title": "The control surface is uneven",
        "coverage_subtitle": "Mechanically detected documentation controls in the same eight default branches",
        "coverage_note": "Presence is detected from paths and workflow text. Absence can mean an external system, not no control.",
        "yes": "present",
        "no": "not detected",
        "footer": "Measured {date} · GitHub REST API · methods and CSVs in the companion repository",
        "in_tree": "in-tree docs",
        "limited": "limited in-tree",
        "split": "split docs",
        "columns": ["README", "Decisions", "Runbook", "Owner file", "Docs CI", "API contract"],
    },
    "es": {
        "cochange_title": "La deriva documental varía por repositorio",
        "cochange_subtitle": "PRs de código mergeados que tocan documentación fuera de release notes frente a archivos de docs sin cambios en 180+ días",
        "x_axis": "PRs de código que tocan docs fuera de release notes (%)",
        "y_axis": "muestra de docs sin cambios en 180+ días (%)",
        "cochange_note": "Ocho repos públicos, una instantánea. Se excluyen toques solo de release notes; muchos cambios de código no requieren docs.",
        "inflation_title": "El co-cambio crudo infla el acoplamiento",
        "inflation_subtitle": "PRs de código mergeados que tocan cualquier documentación frente a solo documentación fuera de release notes, por repositorio",
        "inflation_note": "El punto hueco cuenta cada toque de documentación; el sólido excluye los toques solo de release notes. Donde coinciden, no hubo inflación.",
        "raw": "co-cambio crudo",
        "nonrelease": "co-cambio fuera de release notes",
        "inflation_x_axis": "porcentaje de PRs de código mergeados (%)",
        "coverage_title": "La superficie de control es desigual",
        "coverage_subtitle": "Controles documentales detectados mecánicamente en las mismas ocho ramas por defecto",
        "coverage_note": "La presencia se detecta por rutas y texto de workflows. La ausencia puede significar un sistema externo, no inexistencia.",
        "yes": "presente",
        "no": "no detectado",
        "footer": "Medido el {date} · GitHub REST API · método y CSVs en el repositorio companion",
        "in_tree": "docs in-tree",
        "limited": "in-tree limitada",
        "split": "docs separadas",
        "columns": ["README", "Decisiones", "Runbook", "Archivo owner", "CI docs", "Contrato API"],
    },
}

CONTROL_FIELDS = [
    "readme_present",
    "decision_records_present",
    "runbook_present",
    "ownership_control_present",
    "docs_ci_present",
    "api_contract_present",
]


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


def fmt_number(value: float, lang: str) -> str:
    rendered = f"{value:.1f}".rstrip("0").rstrip(".")
    return rendered.replace(".", ",") if lang == "es" else rendered


def archetype_group(archetype: str) -> str:
    if archetype.startswith("in-tree"):
        return "in_tree"
    if archetype.startswith("limited"):
        return "limited"
    return "split"


def load_rows() -> tuple[list[dict], str]:
    with (DATA / "docs-drift-summary.csv").open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    methodology = json.loads((DATA / "docs-drift-methodology.json").read_text(encoding="utf-8"))
    measured_date = methodology["methodology"]["measuredAt"][:10]
    return rows, measured_date


def render_cochange(rows: list[dict], lang: str, mobile: bool, measured_date: str) -> str:
    labels = LABELS[lang]
    width = 390 if mobile else 780
    height = 720 if mobile else 560
    left = 58 if mobile else 82
    right = 24 if mobile else 48
    top = 126 if mobile else 108
    bottom = 220 if mobile else 180
    plot_w = width - left - right
    plot_h = height - top - bottom
    max_observed_x = max(float(row["nonrelease_cochange_rate"]) for row in rows)
    max_x = min(100.0, max(40.0, math.ceil(max_observed_x / 20) * 20))
    max_y = 100.0

    def sx(value: float) -> float:
        return left + (value / max_x) * plot_w

    def sy(value: float) -> float:
        return top + plot_h - (value / max_y) * plot_h

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(labels["cochange_title"])}</title>',
        f'<desc id="desc">{esc(labels["cochange_subtitle"])}</desc>',
        f'<rect width="{width}" height="{height}" rx="16" fill="#ffffff"/>',
        text(24, 38, labels["cochange_title"], 16.5 if mobile else 20, 780),
    ]
    subtitle_width = 43 if mobile else 86
    for index, line in enumerate(wrap_text(labels["cochange_subtitle"], subtitle_width)):
        parts.append(text(24, 60 + index * 16, line, 12.5 if mobile else 12.5, 450, MUTED))

    x_tick_step = 10 if max_x <= 40 else 20
    for tick in range(0, int(max_x) + 1, x_tick_step):
        x = sx(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top + plot_h}" stroke="{GRID}" stroke-width="1"/>')
        parts.append(text(x, top + plot_h + 22, tick, 11.5, 500, MUTED, "middle"))
    for tick in [0, 25, 50, 75, 100]:
        y = sy(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{left + plot_w}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>')
        parts.append(text(left - 10, y + 4, tick, 11.5, 500, MUTED, "end"))
    parts.append(f'<line x1="{left}" y1="{top + plot_h}" x2="{left + plot_w}" y2="{top + plot_h}" stroke="{INK}" stroke-width="1.2"/>')
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="{INK}" stroke-width="1.2"/>')
    parts.append(text(left + plot_w / 2, top + plot_h + (52 if mobile else 48), labels["x_axis"], 11.8 if mobile else 12, 650, INK, "middle"))
    axis_x = 22 if mobile else 24
    parts.append(f'<text x="{axis_x}" y="{top + plot_h / 2:.1f}" transform="rotate(-90 {axis_x} {top + plot_h / 2:.1f})" font-family="Inter, Arial, sans-serif" font-size="12" font-weight="650" fill="{INK}" text-anchor="middle">{esc(labels["y_axis"])}</text>')

    ordered = sorted(rows, key=lambda row: float(row["nonrelease_cochange_rate"]), reverse=True)
    for row in ordered:
        repo = row["repo"]
        x = sx(float(row["nonrelease_cochange_rate"]))
        y = sy(float(row["stale_180_rate"]))
        color = ARCHETYPE_COLORS[row["archetype"]]
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="8" fill="{color}" fill-opacity="0.88" stroke="#ffffff" stroke-width="2"/>')
        dx, dy, anchor = LABEL_OFFSETS[repo]
        parts.append(text(x + dx, y + dy, repo, 10.5 if mobile else 11.3, 650, INK, anchor))

    legend_y = top + plot_h + (76 if mobile else 68)
    legend_x = left
    for key in ["in_tree", "limited", "split"]:
        color = IN_TREE if key == "in_tree" else LIMITED if key == "limited" else SPLIT
        parts.append(f'<circle cx="{legend_x}" cy="{legend_y}" r="5.5" fill="{color}"/>')
        parts.append(text(legend_x + 10, legend_y + 4, labels[key], 10.5 if mobile else 11, 550, MUTED))
        legend_x += (103 if mobile else 118)

    note_y = height - (110 if mobile else 60)
    note_lines = wrap_text(labels["cochange_note"], 41 if mobile else 92)
    for index, line in enumerate(note_lines):
        parts.append(text(24, note_y + index * 15, line, 11.2 if mobile else 11.3, 500, MUTED))
    footer = labels["footer"].format(date=measured_date)
    footer_lines = wrap_text(footer, 46 if mobile else 96)
    for index, line in enumerate(footer_lines):
        parts.append(text(width / 2, height - 16 - (len(footer_lines) - index - 1) * 14, line, 10.5 if mobile else 10.8, 450, MUTED, "middle"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"




def render_inflation(rows: list[dict], lang: str, mobile: bool, measured_date: str) -> str:
    labels = LABELS[lang]
    width = 390 if mobile else 780
    left = 82 if mobile else 178
    right = 26 if mobile else 40
    top = 128 if mobile else 116
    spacing = 45 if mobile else 34
    plot_w = width - left - right
    max_x = 100.0
    plot_bottom = top + len(rows) * spacing
    note_lines = wrap_text(labels["inflation_note"], 41 if mobile else 92)
    footer_lines = wrap_text(labels["footer"].format(date=measured_date), 46 if mobile else 96)
    legend_y = plot_bottom + (68 if mobile else 64)
    note_y = legend_y + (46 if mobile else 26)
    footer_start = note_y + len(note_lines) * 15 + 12
    height = footer_start + len(footer_lines) * 14 + 8

    def sx(value: float) -> float:
        return left + (value / max_x) * plot_w

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(labels["inflation_title"])}</title>',
        f'<desc id="desc">{esc(labels["inflation_subtitle"])}</desc>',
        f'<rect width="{width}" height="{height}" rx="16" fill="#ffffff"/>',
        text(24, 38, labels["inflation_title"], 16.5 if mobile else 20, 780),
    ]
    for index, line in enumerate(wrap_text(labels["inflation_subtitle"], 44 if mobile else 88)):
        parts.append(text(24, 60 + index * 16, line, 12.5, 450, MUTED))

    for tick in range(0, 101, 20):
        x = sx(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{top - 8}" x2="{x:.1f}" y2="{plot_bottom}" stroke="{GRID}" stroke-width="1"/>')
        parts.append(text(x, plot_bottom + 20, tick, 11.5, 500, MUTED, "middle"))
    parts.append(f'<line x1="{left}" y1="{plot_bottom}" x2="{left + plot_w}" y2="{plot_bottom}" stroke="{INK}" stroke-width="1.2"/>')
    parts.append(text(left + plot_w / 2, plot_bottom + (44 if mobile else 42), labels["inflation_x_axis"], 11.8 if mobile else 12, 650, INK, "middle"))

    ordered = sorted(rows, key=lambda row: (-float(row["cochange_rate"]), -float(row["nonrelease_cochange_rate"]), row["repo"]))
    for index, row in enumerate(ordered):
        repo = row["repo"]
        raw = float(row["cochange_rate"])
        nonrel = float(row["nonrelease_cochange_rate"])
        y = top + index * spacing + spacing / 2
        repo_label = repo.split("/")[-1] if mobile else repo
        parts.append(text(left - 12, y + 4, repo_label, 10.6 if mobile else 11.5, 650, INK, "end"))
        x_raw = sx(raw)
        x_nonrel = sx(nonrel)
        color = ARCHETYPE_COLORS[row["archetype"]]
        if raw != nonrel:
            parts.append(f'<line x1="{x_nonrel:.1f}" y1="{y:.1f}" x2="{x_raw:.1f}" y2="{y:.1f}" stroke="{color}" stroke-width="3" stroke-opacity="0.35" stroke-linecap="round"/>')
            parts.append(f'<circle cx="{x_raw:.1f}" cy="{y:.1f}" r="7" fill="#ffffff" stroke="{MUTED}" stroke-width="2"/>')
            mid = (x_raw + x_nonrel) / 2
            pair = f"{fmt_number(raw, lang)} → {fmt_number(nonrel, lang)}"
            parts.append(text(mid, y - 11, pair, 10 if mobile else 10.5, 650, color, "middle"))
        else:
            parts.append(text(x_nonrel + 12, y + 4, fmt_number(nonrel, lang), 10 if mobile else 10.5, 550, MUTED))
        parts.append(f'<circle cx="{x_nonrel:.1f}" cy="{y:.1f}" r="7" fill="{color}" fill-opacity="0.9" stroke="#ffffff" stroke-width="2"/>')

    parts.append(f'<circle cx="{left}" cy="{legend_y}" r="6" fill="#ffffff" stroke="{MUTED}" stroke-width="2"/>')
    parts.append(text(left + 11, legend_y + 4, labels["raw"], 10.5 if mobile else 11, 550, MUTED))
    solid_x = left if mobile else left + 150
    solid_y = legend_y + 20 if mobile else legend_y
    parts.append(f'<circle cx="{solid_x}" cy="{solid_y}" r="6" fill="{IN_TREE}" fill-opacity="0.9"/>')
    parts.append(text(solid_x + 11, solid_y + 4, labels["nonrelease"], 10.5 if mobile else 11, 550, MUTED))

    for index, line in enumerate(note_lines):
        parts.append(text(24, note_y + index * 15, line, 11.2 if mobile else 11.3, 500, MUTED))
    for index, line in enumerate(footer_lines):
        parts.append(text(width / 2, footer_start + index * 14, line, 10.5 if mobile else 10.8, 450, MUTED, "middle"))
    parts.append("</svg>")
    return chr(10).join(parts) + chr(10)


def render_coverage(rows: list[dict], lang: str, mobile: bool, measured_date: str) -> str:
    labels = LABELS[lang]
    width = 390 if mobile else 780
    height = 760 if mobile else 620
    left = 116 if mobile else 190
    top = 178 if mobile else 112
    cell_w = 39 if mobile else 82
    cell_h = 43 if mobile else 34
    gap = 5 if mobile else 8
    columns = labels["columns"]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(labels["coverage_title"])}</title>',
        f'<desc id="desc">{esc(labels["coverage_subtitle"])}</desc>',
        f'<rect width="{width}" height="{height}" rx="16" fill="#ffffff"/>',
        text(24, 38, labels["coverage_title"], 16.5 if mobile else 20, 780),
    ]
    for index, line in enumerate(wrap_text(labels["coverage_subtitle"], 43 if mobile else 86)):
        parts.append(text(24, 60 + index * 16, line, 12.5, 450, MUTED))

    for col, label in enumerate(columns):
        x = left + col * (cell_w + gap) + cell_w / 2
        if mobile:
            parts.append(
                f'<text x="{x + 3:.1f}" y="{top - 10}" transform="rotate(-90 {x + 3:.1f} {top - 10})" font-family="Inter, Arial, sans-serif" font-size="9.5" font-weight="650" fill="{MUTED}" text-anchor="start">{esc(label)}</text>'
            )
        else:
            parts.append(text(x, top - 16, label, 11.5, 650, MUTED, "middle"))

    for row_index, row in enumerate(rows):
        y = top + row_index * (cell_h + gap)
        repo_label = row["repo"]
        if mobile:
            repo_label = repo_label.split("/")[-1]
        parts.append(text(left - 12, y + cell_h / 2 + 4, repo_label, 10.6 if mobile else 11.5, 650, INK, "end"))
        for col, field in enumerate(CONTROL_FIELDS):
            x = left + col * (cell_w + gap)
            present = row[field] == "1"
            fill = YES if present else NO
            parts.append(f'<rect x="{x}" y="{y}" width="{cell_w}" height="{cell_h}" rx="7" fill="{fill}"/>')
            mark = "✓" if present else "—"
            mark_fill = "#ffffff" if present else NO_INK
            parts.append(text(x + cell_w / 2, y + cell_h / 2 + 4, mark, 13 if mobile else 12, 750, mark_fill, "middle"))

    grid_bottom = top + len(rows) * (cell_h + gap) + 16
    legend_y = grid_bottom + 10
    parts.append(f'<rect x="{left}" y="{legend_y - 10}" width="18" height="18" rx="5" fill="{YES}"/>')
    parts.append(text(left + 24, legend_y + 4, labels["yes"], 11, 550, MUTED))
    no_x = left + (100 if mobile else 120)
    parts.append(f'<rect x="{no_x}" y="{legend_y - 10}" width="18" height="18" rx="5" fill="{NO}"/>')
    parts.append(text(no_x + 24, legend_y + 4, labels["no"], 11, 550, MUTED))

    note_y = height - (105 if mobile else 78)
    note_lines = wrap_text(labels["coverage_note"], 41 if mobile else 90)
    for index, line in enumerate(note_lines):
        parts.append(text(24, note_y + index * 15, line, 11.1 if mobile else 11.3, 500, MUTED))
    footer = labels["footer"].format(date=measured_date)
    footer_lines = wrap_text(footer, 46 if mobile else 96)
    footer_start = height - 16 - (len(footer_lines) - 1) * 14
    for index, line in enumerate(footer_lines):
        parts.append(text(width / 2, footer_start + index * 14, line, 10.5 if mobile else 10.8, 450, MUTED, "middle"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Render documentation-drift SVG charts from the versioned CSV data.")
    parser.add_argument("--output-dir", type=Path, default=RESULTS)
    return parser


def main() -> int:
    args = build_parser().parse_args()
    rows, measured_date = load_rows()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for lang in ["en", "es"]:
        suffix = ".es" if lang == "es" else ""
        (args.output_dir / f"docs-drift-cochange{suffix}.svg").write_text(render_cochange(rows, lang, False, measured_date), encoding="utf-8", newline="\n")
        (args.output_dir / f"docs-drift-cochange-mobile{suffix}.svg").write_text(render_cochange(rows, lang, True, measured_date), encoding="utf-8", newline="\n")
        (args.output_dir / f"docs-drift-inflation{suffix}.svg").write_text(render_inflation(rows, lang, False, measured_date), encoding="utf-8", newline=chr(10))
        (args.output_dir / f"docs-drift-inflation-mobile{suffix}.svg").write_text(render_inflation(rows, lang, True, measured_date), encoding="utf-8", newline=chr(10))
        (args.output_dir / f"docs-control-coverage{suffix}.svg").write_text(render_coverage(rows, lang, False, measured_date), encoding="utf-8", newline="\n")
        (args.output_dir / f"docs-control-coverage-mobile{suffix}.svg").write_text(render_coverage(rows, lang, True, measured_date), encoding="utf-8", newline="\n")
    print("rendered 12 SVG files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
