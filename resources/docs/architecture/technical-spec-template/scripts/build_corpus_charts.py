#!/usr/bin/env python3
"""Build localized SVG charts from the public design-document corpus."""

from __future__ import annotations

import argparse
import csv
import html
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

COLUMNS = [
    "alternatives",
    "drawbacks",
    "goals",
    "risks",
    "test_plan",
    "rollout_upgrade_rollback",
    "non_goals",
    "open_questions",
    "acceptance_or_graduation",
    "implementation_history",
    "approval_metadata",
    "requirement_ids",
]

LABELS = {
    "en": {
        "alternatives": "Alternatives",
        "drawbacks": "Drawbacks",
        "goals": "Goals",
        "risks": "Risks",
        "test_plan": "Test plan",
        "rollout_upgrade_rollback": "Rollout / rollback",
        "non_goals": "Non-goals",
        "open_questions": "Open questions",
        "acceptance_or_graduation": "Acceptance / graduation",
        "implementation_history": "Implementation history",
        "approval_metadata": "Approval metadata",
        "requirement_ids": "Requirement IDs",
        "title": "What public design docs actually carry",
        "mobile_title": "What public design docs carry",
        "subtitle": "Substantive content in 11 public design docs/RFCs · manually coded 2026-12-13",
        "mobile_subtitle": "Substantive content in 11 public design docs/RFCs",
        "caveat": "Empty or N/A scaffold sections count as absent. This is a directional sample, not an industry-wide estimate.",
        "mobile_caveat": "Empty or N/A scaffold counts as absent. Directional sample, not an industry-wide estimate.",
        "source": "Source: corpus/corpus.csv · CockroachDB, Kubernetes, OpenShift, Rust",
        "mobile_source": "Source: corpus/corpus.csv",
        "percent_axis": "share of the 11 documents",
    },
    "es": {
        "alternatives": "Alternativas",
        "drawbacks": "Desventajas",
        "goals": "Objetivos",
        "risks": "Riesgos",
        "test_plan": "Plan de pruebas",
        "rollout_upgrade_rollback": "Rollout / rollback",
        "non_goals": "No objetivos",
        "open_questions": "Preguntas abiertas",
        "acceptance_or_graduation": "Aceptación / graduación",
        "implementation_history": "Historial de implementación",
        "approval_metadata": "Metadatos de aprobación",
        "requirement_ids": "IDs de requisitos",
        "title": "Lo que los design docs públicos sí llevan",
        "mobile_title": "Lo que los design docs sí llevan",
        "subtitle": "Contenido sustantivo en 11 documentos de diseño/RFC públicos · codificación manual 2026-12-13",
        "mobile_subtitle": "Contenido sustantivo en 11 documentos de diseño/RFC públicos",
        "caveat": "Las secciones vacías o N/A cuentan como ausentes. Es una muestra orientativa, no una estimación de toda la industria.",
        "mobile_caveat": "Sección vacía o N/A cuenta como ausente. Muestra orientativa, no estimación de toda la industria.",
        "source": "Fuente: corpus/corpus.csv · CockroachDB, Kubernetes, OpenShift, Rust",
        "mobile_source": "Fuente: corpus/corpus.csv",
        "percent_axis": "proporción de los 11 documentos",
    },
}

COLORS = {
    "bar": "#2563eb",
    "bar_light": "#93c5fd",
    "zero": "#dc2626",
    "text": "#334155",
    "heading": "#0f172a",
    "muted": "#64748b",
    "grid": "#e2e8f0",
    "panel": "#f8fafc",
}


def load_corpus(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def frequencies(rows: list[dict[str, str]]) -> dict[str, tuple[int, int]]:
    result: dict[str, tuple[int, int]] = {}
    for column in COLUMNS:
        count = sum(int(row[column]) for row in rows)
        result[column] = (count, round(count * 100 / len(rows)))
    return result


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def svg_text(x: float, y: float, content: str, size: int, color: str, weight: int = 400, anchor: str = "start") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="Inter, ui-sans-serif, system-ui, sans-serif" '
        f'font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{esc(content)}</text>'
    )


def wrap_note(note: str, width: int) -> list[str]:
    words = note.split()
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


def render_chart(rows: list[dict[str, str]], lang: str, mobile: bool) -> str:
    labels = LABELS[lang]
    freq = frequencies(rows)
    width = 430 if mobile else 980
    height = 815 if mobile else 720
    left = 158 if mobile else 255
    right = 78 if mobile else 72
    top = 142 if mobile else 136
    row_height = 43 if mobile else 39
    bar_height = 20 if mobile else 18
    max_bar = width - left - right

    title = labels["mobile_title" if mobile else "title"]
    subtitle = labels["mobile_subtitle" if mobile else "subtitle"]
    caveat = labels["mobile_caveat" if mobile else "caveat"]
    source = labels["mobile_source" if mobile else "source"]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(title)}</title>',
        f'<desc id="desc">{esc(subtitle + ". " + caveat)}</desc>',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        svg_text(28, 44, title, 24 if mobile else 28, COLORS["heading"], 700),
        svg_text(28, 72, subtitle, 13 if mobile else 14, COLORS["muted"]),
    ]

    for tick in (0, 25, 50, 75, 100):
        x = left + max_bar * tick / 100
        parts.append(f'<line x1="{x:.1f}" y1="{top - 18}" x2="{x:.1f}" y2="{top + row_height * len(COLUMNS) - 8}" stroke="{COLORS["grid"]}" stroke-width="1"/>')
        parts.append(svg_text(x, top - 24, f"{tick}%", 11 if mobile else 10, COLORS["muted"], anchor="middle"))

    for index, column in enumerate(COLUMNS):
        count, percent = freq[column]
        y = top + index * row_height
        label_y = y + 15
        bar_width = max_bar * percent / 100
        color = COLORS["zero"] if percent == 0 else COLORS["bar"]
        if mobile:
            label_lines = wrap_note(labels[column], 20)
            first_y = y + 8 if len(label_lines) > 1 else label_y
            for line_index, label_line in enumerate(label_lines[:2]):
                parts.append(svg_text(left - 12, first_y + line_index * 15, label_line, 14, COLORS["text"], 550, anchor="end"))
        else:
            parts.append(svg_text(left - 12, label_y, labels[column], 13, COLORS["text"], 550, anchor="end"))
        parts.append(f'<rect x="{left}" y="{y}" width="{max_bar}" height="{bar_height}" rx="4" fill="{COLORS["panel"]}"/>')
        if percent > 0:
            parts.append(f'<rect x="{left}" y="{y}" width="{bar_width:.1f}" height="{bar_height}" rx="4" fill="{color}"/>')
        else:
            parts.append(f'<line x1="{left}" y1="{y}" x2="{left}" y2="{y + bar_height}" stroke="{color}" stroke-width="4"/>')
        value = f"{percent}% ({count}/11)"
        value_x = left + bar_width + 8 if percent < 88 else left + bar_width - 8
        anchor = "start" if percent < 88 else "end"
        if percent == 0:
            value_color = COLORS["zero"]
        elif percent >= 88:
            value_color = "#ffffff"
        else:
            value_color = COLORS["text"]
        parts.append(svg_text(value_x, label_y, value, 14 if mobile else 12, value_color, 650, anchor=anchor))

    note_y = top + row_height * len(COLUMNS) + 34
    note_width = 48 if mobile else 100
    for offset, line in enumerate(wrap_note(caveat, note_width)):
        parts.append(svg_text(28, note_y + offset * 18, line, 13 if mobile else 13, COLORS["muted"]))
    source_y = note_y + len(wrap_note(caveat, note_width)) * 18 + 14
    parts.append(svg_text(28, source_y, source, 12 if mobile else 11, COLORS["muted"]))
    parts.append(svg_text(28, source_y + 24, labels["percent_axis"], 11 if mobile else 10, COLORS["muted"]))
    parts.append("</svg>")
    return "\n".join(parts)


def write_charts(out_dir: Path) -> list[Path]:
    rows = load_corpus(ROOT / "corpus" / "corpus.csv")
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for lang in ("en", "es"):
        for mobile in (False, True):
            name = f"spec-section-frequency-{lang}-{'mobile' if mobile else 'desktop'}.svg"
            path = out_dir / name
            path.write_text(render_chart(rows, lang=lang, mobile=mobile), encoding="utf-8")
            written.append(path)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description="Build SVG charts from corpus/corpus.csv.")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "results" / "charts")
    args = parser.parse_args()
    for path in write_charts(args.out_dir):
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
