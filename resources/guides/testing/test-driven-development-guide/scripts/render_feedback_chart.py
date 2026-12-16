"""Render the measured feedback-time data as EN/ES desktop and mobile SVGs."""

from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "feedback-times.json"
RESULTS = ROOT / "results"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
CARD = "#f7f9fc"
PYTHON = "#2563eb"
JS = "#0f766e"
JAVA = "#d97706"
ERROR = "#64748b"

COLORS = {"Python": PYTHON, "JavaScript": JS, "Java": JAVA}
LABELS = {
    "en": {
        "title": "The TDD feedback loop, measured",
        "subtitle": "Mean wall-clock time for the pricing test suites · 15 runs per suite",
        "note": "Includes startup. Pytest plugin autoload is disabled. One machine, not a language benchmark.",
        "seconds": "seconds",
        "stddev": "σ",
        "footer": "Measured {date} · pytest 9.2.0 · Vitest 5.1.2 · JUnit 6.1.3/Maven 3.9.9",
    },
    "es": {
        "title": "El ciclo de feedback de TDD, medido",
        "subtitle": "Tiempo medio wall-clock de las suites de pricing · 15 corridas por suite",
        "note": "Incluye arranque. Autocarga de plugins de pytest desactivada. Una máquina, no una comparativa.",
        "seconds": "segundos",
        "stddev": "σ",
        "footer": "Medido el {date} · pytest 9.2.0 · Vitest 5.1.2 · JUnit 6.1.3/Maven 3.9.9",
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


def fmt_seconds(value: float, lang: str) -> str:
    rendered = f"{value:.2f}s"
    return rendered.replace(".", ",") if lang == "es" else rendered


def render(rows: list[dict], lang: str, mobile: bool, measured_date: str) -> str:
    labels = {**LABELS[lang], "footer": LABELS[lang]["footer"].format(date=measured_date)}
    width = 390 if mobile else 780
    height = 490 if mobile else 380
    chart_x = 112 if mobile else 132
    chart_w = width - chart_x - (44 if mobile else 92)
    first_y = 118 if mobile else 106
    lane_gap = 66 if mobile else 58
    bar_h = 27 if mobile else 25
    max_value = max(row["mean_seconds"] + row["stddev_seconds"] for row in rows) * 1.12

    def sx(value: float) -> float:
        return chart_x + (value / max_value) * chart_w

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(labels["title"])}</title>',
        f'<desc id="desc">{esc(labels["subtitle"])}</desc>',
        f'<rect width="{width}" height="{height}" rx="16" fill="#ffffff"/>',
        text(24, 38, labels["title"], 17 if mobile else 20, 780),
    ]
    subtitle_lines = wrap_text(labels["subtitle"], 43 if mobile else 82)
    for index, line in enumerate(subtitle_lines):
        parts.append(text(24, 59 + index * 16, line, 12.8 if mobile else 12.5, 450, MUTED))

    for tick in [0, 0.5, 1.0, 1.5, 2.0, 2.5]:
        if tick > max_value:
            continue
        x = sx(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{first_y - 18}" x2="{x:.1f}" y2="{first_y + lane_gap * len(rows) - 12}" stroke="{GRID}" stroke-width="1"/>')
        label = fmt_seconds(tick, lang).replace("s", "")
        parts.append(text(x, first_y + lane_gap * len(rows) + 10, label, 12.8 if mobile else 11.2, 450, MUTED, "middle"))

    for index, row in enumerate(rows):
        y = first_y + index * lane_gap
        mean = row["mean_seconds"]
        stddev = row["stddev_seconds"]
        color = COLORS[row["language"]]
        parts.append(text(chart_x - 12, y + bar_h / 2 + 4, row["language"], 12.8 if mobile else 12, 700, INK, "end"))
        parts.append(f'<rect x="{chart_x}" y="{y}" width="{sx(mean) - chart_x:.1f}" height="{bar_h}" rx="6" fill="{color}"/>')
        err_x1 = sx(max(0, mean - stddev))
        err_x2 = sx(mean + stddev)
        err_y = y + bar_h / 2
        parts.append(f'<line x1="{err_x1:.1f}" y1="{err_y}" x2="{err_x2:.1f}" y2="{err_y}" stroke="{ERROR}" stroke-width="2"/>')
        parts.append(f'<line x1="{err_x1:.1f}" y1="{err_y - 5}" x2="{err_x1:.1f}" y2="{err_y + 5}" stroke="{ERROR}" stroke-width="2"/>')
        parts.append(f'<line x1="{err_x2:.1f}" y1="{err_y - 5}" x2="{err_x2:.1f}" y2="{err_y + 5}" stroke="{ERROR}" stroke-width="2"/>')
        value_x = min(sx(mean + stddev) + 8, width - 62)
        parts.append(text(value_x, err_y + 4, fmt_seconds(mean, lang), 12.8 if mobile else 12, 760, color))

    note_y = first_y + lane_gap * len(rows) + 40
    note_lines = wrap_text(labels["note"], 40 if mobile else 86)
    parts.append(f'<rect x="20" y="{note_y - 22}" width="{width - 40}" height="{38 + len(note_lines) * 16}" rx="10" fill="{CARD}" stroke="{GRID}"/>')
    for index, line in enumerate(note_lines):
        parts.append(text(32, note_y + index * 16, line, 12.8 if mobile else 11.5, 500, MUTED))
    if mobile:
        footer_parts = labels["footer"].split(" · ")
        footer_lines = [footer_parts[0], " · ".join(footer_parts[1:3]), *footer_parts[3:]]
        for index, line in enumerate(footer_lines):
            parts.append(text(width / 2, height - 51 + index * 17, line, 12.5, 450, MUTED, "middle"))
    else:
        parts.append(text(width / 2, height - 15, labels["footer"], 11.2, 450, MUTED, "middle"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> int:
    payload = json.loads(DATA.read_text(encoding="utf-8"))
    rows = payload["results"]
    measured_date = payload["methodology"]["date"]
    RESULTS.mkdir(exist_ok=True)
    for lang in ["en", "es"]:
        suffix = ".es" if lang == "es" else ""
        (RESULTS / f"tdd-feedback-loop{suffix}.svg").write_text(render(rows, lang, False, measured_date), encoding="utf-8", newline="\n")
        (RESULTS / f"tdd-feedback-loop-mobile{suffix}.svg").write_text(render(rows, lang, True, measured_date), encoding="utf-8", newline="\n")
    print("rendered 4 SVG files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
