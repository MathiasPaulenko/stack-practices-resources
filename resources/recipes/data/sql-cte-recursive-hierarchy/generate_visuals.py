#!/usr/bin/env python3
"""Generate SVG visuals from the measured recursive-CTE benchmark."""

from __future__ import annotations

import json
import math
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"

COLORS = {
    "ink": "#172033",
    "muted": "#5d6b82",
    "grid": "#d8e0ea",
    "no_index": "#d97706",
    "indexed": "#2563eb",
    "panel": "#f6f8fb",
}


def fmt_ms(value: float, lang: str) -> str:
    if value < 0.1:
        formatted = f"{value:.3f}".rstrip("0").rstrip(".")
    elif value < 1:
        formatted = f"{value:.2f}".rstrip("0").rstrip(".")
    else:
        formatted = f"{value:.1f}".rstrip("0").rstrip(".")
    return formatted.replace(".", ",") if lang == "es" else formatted


def fmt_decimal(value: float, lang: str) -> str:
    formatted = f"{value:.2f}".rstrip("0").rstrip(".")
    return formatted.replace(".", ",") if lang == "es" else formatted


def bar_chart(data: dict, mobile: bool, lang: str) -> str:
    rows = data["results"]
    width, height = (430, 640) if mobile else (760, 570)
    left = 150 if mobile else 205
    right = width - 34
    min_log = math.log10(0.01)
    max_log = math.log10(100)

    def xscale(value: float) -> float:
        return left + (math.log10(value) - min_log) / (max_log - min_log) * (right - left)

    def text(x, y, size, content, fill=COLORS["ink"], weight=400, anchor="start"):
        return (
            f'<text x="{x}" y="{y}" font-family="Inter, Arial, sans-serif" '
            f'font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(str(content))}</text>'
        )

    if lang == "es":
        title = "Qué compra el índice en parent_id" if mobile else "Lo que compra el índice en parent_id"
        subtitle = (
            "PostgreSQL 16 · mediana de 7 tiempos de ejecución · 2026-12-16"
            if mobile
            else "PostgreSQL 16 · mediana de 7 ejecuciones EXPLAIN ANALYZE · 2026-12-16"
        )
        no_index = "sin índice"
        indexed = "con índice"
        selective = "selectiva"
        broad = "amplia"
        note = "El índice cambia mucho en subárboles selectivos; en recorridos amplios el planner puede preferir leer gran parte de la tabla."
        source = (
            "Fuente: results/benchmark.json · fanout 8 determinista · postgres:16"
            if mobile
            else "Fuente: results/benchmark.json · fanout 8 determinista · contenedor postgres:16"
        )
    else:
        title = "What the parent_id index buys"
        subtitle = "PostgreSQL 16 · median of 7 EXPLAIN ANALYZE runs · 2026-12-16"
        no_index = "no index"
        indexed = "indexed"
        selective = "selective"
        broad = "broad"
        note = "The index matters most for selective subtrees; broad traversals can still scan much of the table."
        source = (
            "Source: results/benchmark.json · deterministic fanout-8 · postgres:16"
            if mobile
            else "Source: results/benchmark.json · deterministic fanout-8 tree · postgres:16 container"
        )

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(28 if mobile else 32, 40, 20 if mobile else 24, title, weight=800),
        text(28 if mobile else 32, 64, 12 if mobile else 14, subtitle, fill=COLORS["muted"]),
    ]

    legend_y = 88
    legend_x = 28 if mobile else 430
    parts.append(f'<rect x="{legend_x}" y="{legend_y - 10}" width="12" height="12" rx="2" fill="{COLORS["no_index"]}"/>')
    parts.append(text(legend_x + 18, legend_y + 1, 12, no_index, fill=COLORS["muted"], weight=600))
    parts.append(f'<rect x="{legend_x + 105}" y="{legend_y - 10}" width="12" height="12" rx="2" fill="{COLORS["indexed"]}"/>')
    parts.append(text(legend_x + 123, legend_y + 1, 12, indexed, fill=COLORS["muted"], weight=600))

    plot_top = 112
    row_gap = 57 if mobile else 52
    plot_bottom = plot_top + row_gap * len(rows) + 8

    for tick in [0.01, 0.1, 1, 10, 100]:
        x = xscale(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{plot_top - 8}" x2="{x:.1f}" y2="{plot_bottom}" stroke="{COLORS["grid"]}" stroke-width="1"/>')
        label = "0.01" if tick == 0.01 else ("0.1" if tick == 0.1 else str(tick))
        if lang == "es":
            label = label.replace(".", ",")
        parts.append(text(x, plot_bottom + 20, 11, f"{label} ms", fill=COLORS["muted"], anchor="middle"))

    for index, row in enumerate(rows):
        y = plot_top + index * row_gap
        size_label = f"{row['table_rows'] // 1000}k"
        shape_label = selective if row["shape"] == "selective" else broad
        if lang == "es":
            group = f"{size_label} filas · {shape_label}"
        else:
            group = f"{size_label} rows · {shape_label}"
        parts.append(text(28 if mobile else 32, y + 14, 12, group, weight=700))

        for offset, key, color in [(18, "no_index", COLORS["no_index"]), (33, "indexed", COLORS["indexed"])]:
            value = row[key]["median_ms"]
            x0 = xscale(0.01)
            x1 = xscale(value)
            bar_y = y + offset
            parts.append(f'<rect x="{x0:.1f}" y="{bar_y}" width="{max(2, x1 - x0):.1f}" height="10" rx="2" fill="{color}"/>')
            label_x = min(x1 + 7, right - 42)
            parts.append(text(label_x, bar_y + 9, 11, f"{fmt_ms(value, lang)} ms", fill=COLORS["ink"], weight=600))

        speedup = row["speedup"]
        speed_text = fmt_decimal(speedup, lang) + "×"
        parts.append(text(right, y + 14, 11, speed_text, fill=COLORS["muted"], weight=700, anchor="end"))

    note_y = plot_bottom + (52 if mobile else 48)
    max_chars = 48 if mobile else 96
    words = note.split()
    lines = []
    current = ""
    for word in words:
        if len(current) + len(word) + 1 > max_chars:
            lines.append(current)
            current = word
        else:
            current = f"{current} {word}".strip()
    if current:
        lines.append(current)
    for i, line in enumerate(lines[:3]):
        parts.append(text(28 if mobile else 32, note_y + i * 18, 12, line, fill=COLORS["muted"]))
    parts.append(text(28 if mobile else 32, height - 24, 11, source, fill=COLORS["muted"]))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> None:
    data = json.loads((RESULTS / "benchmark.json").read_text(encoding="utf-8"))
    outputs = {
        "sql-cte-index-benchmark.svg": bar_chart(data, mobile=False, lang="en"),
        "sql-cte-index-benchmark.es.svg": bar_chart(data, mobile=False, lang="es"),
        "sql-cte-index-benchmark-mobile.svg": bar_chart(data, mobile=True, lang="en"),
        "sql-cte-index-benchmark-mobile.es.svg": bar_chart(data, mobile=True, lang="es"),
    }
    for name, content in outputs.items():
        path = RESULTS / name
        path.write_text(content, encoding="utf-8")
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
