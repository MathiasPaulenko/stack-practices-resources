"""Generate the validation-cost evidence SVGs from measured results.

Reads results/benchmark-results.json and writes four files next to it:
desktop and mobile compositions, in English and Spanish. The measurement
date in the footer comes from the JSON itself, never from the clock.
"""

import argparse
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"
INK = "#1c2530"
MUTED = "#5c6b7a"
GRID = "#dbe3ea"

CONFIGS = [
    "pandas-builtin",
    "pandas-custom-vectorized",
    "pandas-custom-elementwise",
    "polars-builtin",
]
COLORS = {
    "pandas-builtin": "#1e62b3",
    "pandas-custom-vectorized": "#0e7a4f",
    "pandas-custom-elementwise": "#c43d3d",
    "polars-builtin": "#6a4ca3",
}
DASHED = {"pandas-custom-elementwise"}

T = {
    "en": {
        "title": "Validation cost is about how you write checks, not the engine",
        "subtitle": "Median wall time validating the same valid orders batch, 5 repetitions, log scale",
        "y_label": "milliseconds",
        "source": "Source: results/benchmark-results.json · measured {date} · pandera 0.37.1, pandas 3.1.2, polars 2.2.0, Python 3.12.10, Windows 11",
        "labels": {
            "pandas-builtin": "pandas built-in checks",
            "pandas-custom-vectorized": "pandas custom check, vectorized",
            "pandas-custom-elementwise": "pandas custom check, element-wise",
            "polars-builtin": "polars built-in checks",
        },
        "gap": "10x for the same rule",
        "rows": {"10000": "10K rows", "100000": "100K rows", "1000000": "1M rows"},
    },
    "es": {
        "title": "El coste de validar depende de cómo escribes los checks, no del motor",
        "subtitle": "Mediana de tiempo validando el mismo lote válido de pedidos, 5 repeticiones, escala logarítmica",
        "y_label": "milisegundos",
        "source": "Fuente: results/benchmark-results.json · medido el {date} · pandera 0.37.1, pandas 3.1.2, polars 2.2.0, Python 3.12.10, Windows 11",
        "labels": {
            "pandas-builtin": "pandas checks incorporados",
            "pandas-custom-vectorized": "pandas check personalizado vectorizado",
            "pandas-custom-elementwise": "pandas check personalizado por elemento",
            "polars-builtin": "polars checks incorporados",
        },
        "gap": "10x por la misma regla",
        "rows": {"10000": "10K filas", "100000": "100K filas", "1000000": "1M filas"},
    },
}


def esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(parts, x, y, content, size=13, fill=INK, anchor="start", weight=None):
    weight_attr = f' font-weight="{weight}"' if weight else ""
    parts.append(
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" '
        f'fill="{fill}" text-anchor="{anchor}"{weight_attr}>{esc(content)}</text>'
    )


def build_chart(data: dict, lang: str, mobile: bool) -> str:
    labels = T[lang]
    medians = data["medians_seconds"]
    sizes = sorted(data["methodology"]["sizes"])
    date = data["measured_at"][:10]

    width, height = (420, 640) if mobile else (960, 520)
    plot_left = 70
    plot_right = width - 30
    plot_top = 106 if mobile else 90
    plot_bottom = height - (150 if mobile else 110)

    max_ms = max(medians[f"{c}@{r}"] for c in CONFIGS for r in sizes) * 1000
    y_lo = 1.0
    y_hi = 10 ** math.ceil(math.log10(max_ms))

    def x_pos(rows: int) -> float:
        frac = (math.log10(rows) - math.log10(min(sizes))) / (
            math.log10(max(sizes)) - math.log10(min(sizes))
        )
        return plot_left + frac * (plot_right - plot_left)

    def y_pos(ms: float) -> float:
        frac = (math.log10(ms) - math.log10(y_lo)) / (math.log10(y_hi) - math.log10(y_lo))
        return plot_bottom - frac * (plot_bottom - plot_top)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
    ]

    if mobile:
        title = labels["title"]
        words = title.split()
        mid = len(words) // 2
        text(parts, 24, 30, " ".join(words[:mid]), size=14, weight="600")
        text(parts, 24, 47, " ".join(words[mid:]), size=14, weight="600")
        subtitle = labels["subtitle"]
        words = subtitle.split()
        line1 = " ".join(words[:9])
        line2 = " ".join(words[9:])
        text(parts, 24, 66, line1, size=11.5, fill=MUTED)
        text(parts, 24, 81, line2, size=11.5, fill=MUTED)
    else:
        text(parts, 24, 34, labels["title"], size=17, weight="600")
        text(parts, 24, 56, labels["subtitle"], size=13, fill=MUTED)

    # gridlines at powers of 10 ms
    ms = y_lo
    while ms <= y_hi:
        y = y_pos(ms)
        parts.append(
            f'<line x1="{plot_left}" y1="{y:.1f}" x2="{plot_right}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>'
        )
        label = f"{ms:g}"
        text(parts, plot_left - 8, y + 4, label, size=11, fill=MUTED, anchor="end")
        ms *= 10
    text(parts, plot_left - 8, y_pos(y_hi) - 8, labels["y_label"], size=11, fill=MUTED, anchor="end")

    # x axis labels
    for rows in sizes:
        x = x_pos(rows)
        parts.append(
            f'<line x1="{x:.1f}" y1="{plot_bottom}" x2="{x:.1f}" y2="{plot_bottom + 5}" stroke="{MUTED}" stroke-width="1"/>'
        )
        text(parts, x, plot_bottom + 20, labels["rows"][str(rows)], size=12, fill=MUTED, anchor="middle")

    # lines
    for config in CONFIGS:
        points = [
            (x_pos(rows), y_pos(medians[f"{config}@{rows}"] * 1000))
            for rows in sizes
        ]
        path = " ".join(f"{'M' if i == 0 else 'L'}{x:.1f},{y:.1f}" for i, (x, y) in enumerate(points))
        dash = ' stroke-dasharray="6,4"' if config in DASHED else ""
        parts.append(
            f'<path d="{path}" fill="none" stroke="{COLORS[config]}" stroke-width="2.5"{dash}/>'
        )
        for x, y in points:
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{COLORS[config]}"/>')

    # gap annotation at 1M rows: vectorized vs element-wise (desktop only —
    # on mobile the legend already carries both values and space is tight)
    if not mobile:
        x1m = x_pos(max(sizes))
        y_vec = y_pos(medians[f"pandas-custom-vectorized@{max(sizes)}"] * 1000)
        y_elem = y_pos(medians[f"pandas-custom-elementwise@{max(sizes)}"] * 1000)
        parts.append(
            f'<line x1="{x1m + 10}" y1="{y_vec:.1f}" x2="{x1m + 10}" y2="{y_elem:.1f}" stroke="{MUTED}" stroke-width="1.2"/>'
        )
        text(parts, x1m - 6, (y_vec + y_elem) / 2, labels["gap"], size=11, fill=MUTED, anchor="end")

    # legend with median values at 1M rows
    legend_y = plot_bottom + 44
    for i, config in enumerate(CONFIGS):
        if mobile:
            lx = 24
            ly = legend_y + i * 22
        else:
            lx = plot_left + (i % 2) * ((plot_right - plot_left) / 2)
            ly = legend_y + (i // 2) * 24
        dash = ' stroke-dasharray="6,4"' if config in DASHED else ""
        parts.append(
            f'<line x1="{lx}" y1="{ly - 4}" x2="{lx + 26}" y2="{ly - 4}" stroke="{COLORS[config]}" stroke-width="2.5"{dash}/>'
        )
        ms_val = medians[f"{config}@{max(sizes)}"] * 1000
        label = f'{labels["labels"][config]} — {ms_val:.0f} ms @ 1M'
        text(parts, lx + 32, ly, label, size=11.5, fill=INK)

    source = labels["source"].format(date=date)
    if mobile:
        midpoint = source.find("·", len(source) // 3)
        if midpoint == -1:
            midpoint = len(source) // 2
        text(parts, 20, height - 30, source[:midpoint].strip(), size=10.5, fill=MUTED)
        text(parts, 20, height - 15, source[midpoint + 1:].strip(), size=10.5, fill=MUTED)
    else:
        text(parts, 24, height - 16, source, size=11, fill=MUTED)

    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(ROOT / "results" / "benchmark-results.json"))
    parser.add_argument("--output-dir", default=str(ROOT / "results"))
    args = parser.parse_args()

    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    outputs = {
        "pandera-validation-cost.svg": build_chart(data, "en", mobile=False),
        "pandera-validation-cost-mobile.svg": build_chart(data, "en", mobile=True),
        "pandera-validation-cost.es.svg": build_chart(data, "es", mobile=False),
        "pandera-validation-cost-mobile.es.svg": build_chart(data, "es", mobile=True),
    }
    for name, content in outputs.items():
        (output_dir / name).write_text(content, encoding="utf-8")
        print(f"wrote {output_dir / name}")


if __name__ == "__main__":
    main()
