#!/usr/bin/env python3
"""Render the measured rebuild-time comparison chart from build-matrix.json."""

from __future__ import annotations

import json
import math
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "benchmarks" / "results"
DATA_PATH = RESULTS / "build-matrix.json"

LANG_ORDER = ["node", "python", "go", "java"]

TEXT = {
    "en": {
        "title": "What layer ordering and cache mounts save on rebuilds",
        "subtitle": "One-line edits on measured toy services; single run per configuration — the large gaps are the signal",
        "source_panel": "Rebuild after editing application source (seconds, log scale)",
        "dep_panel": "Rebuild after editing the dependency manifest (seconds, log scale)",
        "naive": "badly ordered",
        "ordered": "dependency-first",
        "nomount": "no cache mount",
        "mount": "cache mount",
        "source": "Source: benchmarks/results/build-matrix.json",
        "measured": "measured {date} · Docker {docker} · buildx {buildx}",
        "mobile_title": "Rebuild cost by Dockerfile layout",
        "mobile_subtitle": "Measured toy services · single run per configuration",
        "mobile_source": "build-matrix.json · measured {date}",
        "mobile_source_panel": "Editing app source (seconds, log scale)",
        "mobile_dep_panel": "Editing dependencies (seconds, log scale)",
    },
    "es": {
        "title": "Lo que ahorran el orden de capas y los cache mounts en rebuilds",
        "subtitle": "Ediciones de una línea en servicios de ejemplo medidos; una corrida por configuración — la señal está en las brechas grandes",
        "source_panel": "Rebuild tras editar el código fuente (segundos, escala log)",
        "dep_panel": "Rebuild tras editar el manifiesto de dependencias (segundos, escala log)",
        "naive": "mal ordenado",
        "ordered": "dependencias primero",
        "nomount": "sin cache mount",
        "mount": "cache mount",
        "source": "Fuente: benchmarks/results/build-matrix.json",
        "measured": "medido el {date} · Docker {docker} · buildx {buildx}",
        "mobile_title": "Coste de rebuild según el layout",
        "mobile_subtitle": "Servicios medidos · una corrida por configuración",
        "mobile_source": "build-matrix.json · medido el {date}",
        "mobile_source_panel": "Editando el código (segundos, log)",
        "mobile_dep_panel": "Editando dependencias (segundos, log)",
    },
}

COLORS = {
    "naive": "#b45309",
    "ordered": "#0f766e",
    "nomount": "#64748b",
    "mount": "#2563eb",
    "text": "#172033",
    "muted": "#667085",
    "grid": "#d9e2ec",
    "panel": "#f8fafc",
}


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt_s(value: float, lang: str) -> str:
    if value >= 100:
        formatted = f"{value:.0f}"
    elif value >= 10:
        formatted = f"{value:.1f}".rstrip("0").rstrip(".")
    else:
        formatted = f"{value:.2f}".rstrip("0").rstrip(".")
    return formatted.replace(".", ",") if lang == "es" else formatted


def log_x(value: float, minimum: float, maximum: float, x0: float, width: float) -> float:
    lo = math.log10(minimum)
    hi = math.log10(maximum)
    return x0 + ((math.log10(max(value, minimum)) - lo) / (hi - lo)) * width


def bar_panel(
    x: float,
    y: float,
    width: float,
    row_gap: float,
    title: str,
    rows: list[dict[str, float | str]],
    first_key: str,
    second_key: str,
    first_label: str,
    second_label: str,
    ticks: list[float],
    minimum: float,
    maximum: float,
    lang: str,
) -> str:
    label_width = 74 if width < 500 else 86
    plot_x = x + label_width
    plot_width = width - label_width - 58
    panel_height = row_gap * len(rows) + 42
    out = [
        f'<text x="{x}" y="{y}" class="panel-title">{esc(title)}</text>',
        f'<rect x="{x}" y="{y + 12}" width="{width}" height="{panel_height}" rx="12" fill="{COLORS["panel"]}"/>',
    ]
    axis_y = y + 30
    for tick in ticks:
        tx = log_x(tick, minimum, maximum, plot_x, plot_width)
        out.append(f'<line x1="{tx:.1f}" y1="{axis_y}" x2="{tx:.1f}" y2="{axis_y + row_gap * len(rows)}" stroke="{COLORS["grid"]}" stroke-width="1"/>')
        out.append(f'<text x="{tx:.1f}" y="{axis_y + row_gap * len(rows) + 18}" class="tick" text-anchor="middle">{esc(fmt_s(tick, lang))}</text>')

    for idx, row in enumerate(rows):
        row_y = axis_y + idx * row_gap + 12
        out.append(f'<text x="{x}" y="{row_y + 21}" class="lang">{esc(str(row["language"]))}</text>')
        for series_idx, key in enumerate([first_key, second_key]):
            value = float(row[key])
            bar_y = row_y + series_idx * 18
            x_end = log_x(value, minimum, maximum, plot_x, plot_width)
            out.append(f'<rect x="{plot_x}" y="{bar_y}" width="{max(2, x_end - plot_x):.1f}" height="12" rx="3" fill="{COLORS[key]}"/>')
            label_x = min(x_end + 7, x + width - 48)
            out.append(f'<text x="{label_x:.1f}" y="{bar_y + 10}" class="value">{esc(fmt_s(value, lang))}</text>')
    legend_y = y + panel_height + 30
    out.append(f'<rect x="{plot_x}" y="{legend_y - 10}" width="12" height="12" rx="2" fill="{COLORS[first_key]}"/>')
    out.append(f'<text x="{plot_x + 17}" y="{legend_y}" class="legend">{esc(first_label)}</text>')
    second_y = legend_y + 18
    out.append(f'<rect x="{plot_x}" y="{second_y - 10}" width="12" height="12" rx="2" fill="{COLORS[second_key]}"/>')
    out.append(f'<text x="{plot_x + 17}" y="{second_y}" class="legend">{esc(second_label)}</text>')
    return "\n".join(out)


def render(lang: str, mobile: bool, data: dict) -> str:
    t = TEXT[lang]
    rows_by_key = {(r["language"], r["variant"]): r for r in data["rows"]}
    source_rows = []
    dep_rows = []
    for language in LANG_ORDER:
        naive = rows_by_key[(language, "naive")]
        ordered = rows_by_key[(language, "ordered")]
        cachemount = rows_by_key[(language, "cachemount")]
        source_rows.append(
            {
                "language": language,
                "naive": float(naive["sourceRebuildSeconds"]),
                "ordered": float(ordered["sourceRebuildSeconds"]),
            }
        )
        dep_rows.append(
            {
                "language": language,
                "nomount": float(ordered["dependencyRebuildSeconds"]),
                "mount": float(cachemount["dependencyRebuildSeconds"]),
            }
        )

    if mobile:
        width, height = 430, 880
        panel_width = 382
        source_panel = bar_panel(24, 100, panel_width, 64, t["mobile_source_panel"], source_rows, "naive", "ordered", t["naive"], t["ordered"], [1, 10, 100], 1, 130, lang)
        dep_panel = bar_panel(24, 480, panel_width, 64, t["mobile_dep_panel"], dep_rows, "nomount", "mount", t["nomount"], t["mount"], [1, 10, 100], 1, 130, lang)
    else:
        width, height = 1120, 610
        panel_width = 500
        source_panel = bar_panel(48, 104, panel_width, 82, t["source_panel"], source_rows, "naive", "ordered", t["naive"], t["ordered"], [1, 10, 100], 1, 130, lang)
        dep_panel = bar_panel(596, 104, panel_width, 82, t["dep_panel"], dep_rows, "nomount", "mount", t["nomount"], t["mount"], [1, 10, 100], 1, 130, lang)

    methodology = data["methodology"]
    if mobile:
        title = t["mobile_title"]
        subtitle = t["mobile_subtitle"]
        source_line = t["mobile_source"].format(date=methodology["measuredAt"])
    else:
        title = t["title"]
        subtitle = t["subtitle"]
        footer = t["measured"].format(
            date=methodology["measuredAt"],
            docker=methodology["dockerServer"],
            buildx=methodology["buildx"],
        )
        source_line = f'{t["source"]} · {footer}'
    margin = 24 if mobile else 48
    title_size = 23 if mobile else 26
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">
<title id="title">{esc(title)}</title>
<desc id="desc">{esc(subtitle)}</desc>
<style>
  text {{ font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; fill: {COLORS["text"]}; }}
  .title {{ font-size: {title_size}px; font-weight: 700; }}
  .subtitle {{ font-size: 14px; fill: {COLORS["muted"]}; }}
  .panel-title {{ font-size: 15px; font-weight: 700; }}
  .lang {{ font-size: 13px; font-weight: 700; }}
  .tick, .value, .legend, .foot {{ font-size: 11px; fill: {COLORS["muted"]}; }}
  .value {{ fill: {COLORS["text"]}; font-weight: 600; }}
</style>
<rect width="{width}" height="{height}" fill="#ffffff"/>
<text x="{margin}" y="42" class="title">{esc(title)}</text>
<text x="{margin}" y="68" class="subtitle">{esc(subtitle)}</text>
{source_panel}
{dep_panel}
<text x="{margin}" y="{height - 34}" class="foot">{esc(source_line)}</text>
</svg>
'''


def main() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    outputs = {
        "build-rebuild-times.svg": render("en", False, data),
        "build-rebuild-times-mobile.svg": render("en", True, data),
        "build-rebuild-times.es.svg": render("es", False, data),
        "build-rebuild-times-mobile.es.svg": render("es", True, data),
    }
    for name, svg in outputs.items():
        ET.fromstring(svg)
        (RESULTS / name).write_text(svg, encoding="utf-8")
        print(RESULTS / name)


if __name__ == "__main__":
    main()
