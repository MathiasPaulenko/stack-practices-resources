#!/usr/bin/env python3
"""Generate localized consumer-cadence diagrams from the access-log fixture."""

from __future__ import annotations

import argparse
import json
from datetime import date, datetime
from pathlib import Path
from xml.sax.saxutils import escape

import analyze_access_log

FONT = "Inter, Arial, sans-serif"
INK = "#172033"
MUTED = "#5d6b82"
LINE = "#d8e0ea"
BG = "#ffffff"
BLUE = "#2f6f9f"
AMBER = "#b7791f"
GRAY = "#68758a"
PURPLE = "#73579a"

COPY = {
    "en": {
        "title": "Counts hide cadence",
        "subtitle": "Synthetic fixture · 2026-10-01 → 2026-12-01",
        "source": "Source: fixtures/access-log.jsonl · synthetic data",
        "callout": "Three monthly finance calls can matter more than four synthetic checks. Counts alone flatten that difference.",
        "labels": {
            "finance-batch": ("finance-batch", "business dependency"),
            "unknown-32d71a486b": ("unknown-32d71a486b", "Excel/BI, owner unknown"),
            "uptime-checker": ("uptime-checker", "synthetic monitor"),
            "unknown-d1516928c6": ("unknown-d1516928c6", "one-shot export"),
        },
        "request_one": "request",
        "request_many": "requests",
        "months": {10: "Oct", 11: "Nov", 12: "Dec"},
    },
    "es": {
        "title": "El conteo oculta la cadencia",
        "subtitle": "Fixture sintético · 2026-10-01 → 2026-12-01",
        "source": "Fuente: fixtures/access-log.jsonl · datos sintéticos",
        "callout": "Tres llamadas mensuales de finanzas pueden pesar más que cuatro checks sintéticos. El conteo aplana esa diferencia.",
        "labels": {
            "finance-batch": ("finance-batch", "dependencia de negocio"),
            "unknown-32d71a486b": ("unknown-32d71a486b", "Excel/BI, sin responsable"),
            "uptime-checker": ("uptime-checker", "monitor sintético"),
            "unknown-d1516928c6": ("unknown-d1516928c6", "exportación única"),
        },
        "request_one": "petición",
        "request_many": "peticiones",
        "months": {10: "oct", 11: "nov", 12: "dic"},
    },
}

KIND_COLORS = {
    "business": BLUE,
    "unknown": AMBER,
    "monitor": GRAY,
    "oneshot": PURPLE,
}

ORDER = ["finance-batch", "unknown-32d71a486b", "uptime-checker", "unknown-d1516928c6"]


def text(x: float, y: float, value: str, size: int = 12, weight: int = 500, fill: str = INK, anchor: str = "start") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(value)}</text>'
    )


def wrap_words(value: str, limit: int) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in value.split():
        candidate = f"{current} {word}".strip()
        if current and len(candidate) > limit:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def parse_day(entry: dict) -> date:
    return datetime.fromisoformat(str(entry["timestamp"]).replace("Z", "+00:00")).date()


def load_groups(path: Path) -> dict[str, list[dict]]:
    entries = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    groups: dict[str, list[dict]] = {client: [] for client in ORDER}
    for entry in entries:
        client = analyze_access_log.client_key(entry)
        groups.setdefault(client, []).append(entry)
    missing = [client for client in ORDER if not groups.get(client)]
    if missing:
        raise ValueError(f"fixture is missing expected clients: {', '.join(missing)}")
    return {client: groups[client] for client in ORDER}


def kind_for(client: str, entries: list[dict]) -> str:
    if client == "finance-batch":
        return "business"
    if client == "uptime-checker":
        return "monitor"
    if any("Excel" in str(entry.get("user_agent", "")) for entry in entries):
        return "unknown"
    return "oneshot"


def date_label(day: date, months: dict[int, str], lang: str) -> str:
    month = months[day.month]
    return f"{month} {day.day}" if lang == "en" else f"{day.day} {month}"


def render(lang: str, variant: str, groups: dict[str, list[dict]]) -> str:
    copy = COPY[lang]
    if variant == "desktop":
        width, height = 920, 390
        x_label, x_plot, x_end = 28, 230, 880
        y0, row_gap = 108, 58
        title_size, subtitle_size, label_size, small_size = 20, 12, 12, 10
        ticks = [(10, 1), (10, 15), (11, 1), (11, 15), (12, 1)]
        callout_limit = 92
    elif variant == "tablet":
        width, height = 700, 410
        x_label, x_plot, x_end = 24, 190, 668
        y0, row_gap = 112, 58
        title_size, subtitle_size, label_size, small_size = 18, 12, 11, 10
        ticks = [(10, 1), (10, 15), (11, 1), (11, 15), (12, 1)]
        callout_limit = 72
    else:
        width, height = 340, 520
        x_label, x_plot, x_end = 18, 165, 322
        y0, row_gap = 104, 76
        title_size, subtitle_size, label_size, small_size = 15, 10, 9, 9
        ticks = [(10, 1), (11, 1), (12, 1)]
        callout_limit = 39

    days = sorted(parse_day(entry) for entries in groups.values() for entry in entries)
    start, end = days[0], days[-1]
    span = max(1, (end - start).days)

    def x_for(day: date) -> float:
        return x_plot + ((day - start).days / span) * (x_end - x_plot)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" fill="{BG}"/>',
        text(x_label, 34, copy["title"], title_size, 800),
        text(x_label, 56, copy["subtitle"], subtitle_size, 400, MUTED),
    ]

    axis_top = y0 - 26
    axis_bottom = y0 + row_gap * 3 + 22
    for month, day in ticks:
        tick_day = date(2026, month, day)
        x = x_for(tick_day)
        parts.append(f'<line x1="{x:.1f}" y1="{axis_top}" x2="{x:.1f}" y2="{axis_bottom}" stroke="{LINE}" stroke-width="1"/>')
        parts.append(text(x, axis_top - 8, date_label(tick_day, copy["months"], lang), small_size, 500, MUTED, "middle"))

    for row_index, client in enumerate(ORDER):
        entries = groups[client]
        kind = kind_for(client, entries)
        color = KIND_COLORS[kind]
        y = y0 + row_index * row_gap
        label, description = copy["labels"][client]
        parts.append(f'<line x1="{x_plot}" y1="{y}" x2="{x_end}" y2="{y}" stroke="{LINE}" stroke-width="1.5"/>')
        parts.append(f'<circle cx="{x_label + 5}" cy="{y - 13}" r="5" fill="{color}"/>')
        parts.append(text(x_label + 15, y - 9, label, label_size, 750))
        noun = copy["request_many"] if len(entries) != 1 else copy["request_one"]
        count_text = f"{len(entries)} {noun} · {description}"
        parts.append(text(x_label + 15, y + 14, count_text, small_size, 450, MUTED))
        for entry in entries:
            x = x_for(parse_day(entry))
            radius = 5 if variant != "mobile" else 4
            parts.append(f'<circle cx="{x:.1f}" cy="{y}" r="{radius}" fill="{color}" stroke="#ffffff" stroke-width="1.5"/>')

    callout_y = axis_bottom + 34
    callout_lines = wrap_words(copy["callout"], callout_limit)
    box_height = 25 + 15 * (len(callout_lines) - 1)
    parts.append(f'<rect x="{x_label}" y="{callout_y - 20}" width="{width - 2 * x_label}" height="{box_height}" rx="8" fill="#eef4f8"/>')
    for offset, line in enumerate(callout_lines):
        parts.append(text(x_label + 14, callout_y - 3 + offset * 15, line, small_size + 1, 650, BLUE))
    source_y = height - 16 if variant != "mobile" else height - 14
    parts.append(text(x_label, source_y, copy["source"], 9 if variant == "mobile" else 10, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", type=Path, default=Path("fixtures/access-log.jsonl"))
    parser.add_argument("--out", type=Path, default=Path("assets"))
    args = parser.parse_args()
    groups = load_groups(args.fixture)
    args.out.mkdir(parents=True, exist_ok=True)
    for lang in ("en", "es"):
        for variant in ("desktop", "tablet", "mobile"):
            suffix = "" if variant == "desktop" else f"-{variant}"
            path = args.out / f"consumer-cadence-{lang}{suffix}.svg"
            path.write_text(render(lang, variant, groups), encoding="utf-8", newline="\n")
            print(path.as_posix())


if __name__ == "__main__":
    main()
