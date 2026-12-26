#!/usr/bin/env python3
"""Render bilingual evidence figures from the verified k6 lab datasets."""

from __future__ import annotations

import csv
import html
import json
import math
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence"
OUT = ROOT / "figures"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
PANEL = "#f7f9fc"
BLUE = "#2563eb"
TEAL = "#0f766e"
AMBER = "#b45309"
PURPLE = "#7c3aed"
GREEN = "#15803d"
WHITE = "#ffffff"
FONT = "Inter, Arial, sans-serif"
MONO = "Consolas, Courier New, monospace"

ENDPOINT_COLORS = {
    "product_list": BLUE,
    "product_detail": TEAL,
    "cart_write": AMBER,
    "checkout_write": PURPLE,
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def fmt(value: float, digits: int = 2, lang: str = "en") -> str:
    rendered = f"{value:.{digits}f}"
    return rendered.replace(".", ",") if lang == "es" else rendered


def text(
    x: float,
    y: float,
    value: object,
    size: float = 12,
    weight: int = 400,
    fill: str = INK,
    anchor: str = "start",
    family: str = FONT,
    opacity: float | None = None,
) -> str:
    opacity_attr = f' opacity="{opacity}"' if opacity is not None else ""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}"{opacity_attr}>{esc(value)}</text>'
    )


def line(x1: float, y1: float, x2: float, y2: float, stroke: str = GRID, width: float = 1, dash: str | None = None, opacity: float | None = None) -> str:
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    opacity_attr = f' opacity="{opacity}"' if opacity is not None else ""
    return (
        f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
        f'stroke="{stroke}" stroke-width="{width}" stroke-linecap="round"{dash_attr}{opacity_attr}/>'
    )


def rect(x: float, y: float, width: float, height: float, fill: str, rx: float = 6, stroke: str | None = None, opacity: float | None = None) -> str:
    stroke_attr = f' stroke="{stroke}"' if stroke else ""
    opacity_attr = f' opacity="{opacity}"' if opacity is not None else ""
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height}" rx="{rx}" fill="{fill}"{stroke_attr}{opacity_attr}/>'


def circle(cx: float, cy: float, r: float, fill: str, stroke: str | None = None, width: float = 1) -> str:
    stroke_attr = f' stroke="{stroke}" stroke-width="{width}"' if stroke else ""
    return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="{fill}"{stroke_attr}/>'


def header(width: int, height: int, title: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<title>{esc(title)}</title>',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
    ]


def percentile(values: list[float], percent: float) -> float:
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * percent / 100
    low = math.floor(position)
    high = math.ceil(position)
    if low == high:
        return ordered[low]
    return ordered[low] * (high - position) + ordered[high] * (position - low)


def read_csv(name: str) -> list[dict[str, str]]:
    with (EVIDENCE / name).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def measured_at() -> str:
    data = json.loads((EVIDENCE / "applied-mix.json").read_text(encoding="utf-8"))
    return data["methodology"]["measuredAt"]


def spacing_rows() -> dict[str, list[dict[str, float | str]]]:
    grouped: dict[str, list[dict[str, float | str]]] = defaultdict(list)
    for row in read_csv("start-spacing.csv"):
        grouped[row["endpoint"]].append(
            {
                "endpoint": row["endpoint"],
                "gap_index": int(row["gap_index"]),
                "gap_ms": float(row["gap_ms"]),
                "target_gap_ms": float(row["target_gap_ms"]),
                "deviation_percent": float(row["deviation_percent"]),
            }
        )
    return dict(grouped)


def spacing_strings(lang: str) -> dict[str, str]:
    if lang == "es":
        return {
            "title": "El espaciado medido sigue la cadencia configurada",
            "title_mobile_1": "Espaciado medido",
            "title_mobile_2": "contra cadencia configurada",
            "subtitle": "Inicios reconstruidos desde el JSON de k6 · medido {date}",
            "subtitle_mobile": "Inicios reconstruidos · {date}",
            "target": "objetivo",
            "gaps": "intervalos",
            "median": "mediana",
            "legend_minmax": "mín-máx",
            "legend_band": "p5-p95",
            "legend_median": "mediana",
            "axis": "desviación respecto al intervalo objetivo",
            "source": "Fuente: evidence/start-spacing.csv · generado por scripts/verify_lab.py",
            "source_mobile": "Fuente: evidence/start-spacing.csv",
        }
    return {
        "title": "Measured start spacing tracks the configured cadence",
        "title_mobile_1": "Measured start spacing",
        "title_mobile_2": "vs configured cadence",
        "subtitle": "Starts reconstructed from k6 JSON output · measured {date}",
        "subtitle_mobile": "Reconstructed starts · {date}",
        "target": "target",
        "gaps": "gaps",
        "median": "median",
        "legend_minmax": "min-max",
        "legend_band": "p5-p95",
        "legend_median": "median",
        "axis": "deviation from target gap",
        "source": "Source: evidence/start-spacing.csv · generated by scripts/verify_lab.py",
        "source_mobile": "Source: evidence/start-spacing.csv",
    }


def spacing_stats() -> list[dict[str, object]]:
    stats = []
    for endpoint, rows in spacing_rows().items():
        deviations = [float(row["deviation_percent"]) for row in rows]
        target_gap = float(rows[0]["target_gap_ms"])
        rate = 1000 / target_gap
        stats.append(
            {
                "endpoint": endpoint,
                "rows": len(rows),
                "rate": rate,
                "target_gap": target_gap,
                "min": min(deviations),
                "p5": percentile(deviations, 5),
                "p25": percentile(deviations, 25),
                "median": percentile(deviations, 50),
                "p75": percentile(deviations, 75),
                "p95": percentile(deviations, 95),
                "max": max(deviations),
            }
        )
    order = {"product_list": 0, "product_detail": 1, "cart_write": 2, "checkout_write": 3}
    return sorted(stats, key=lambda row: order[str(row["endpoint"])])


def deviation_scale(x0: float, width: float):
    def scale(deviation: float) -> float:
        return x0 + (deviation + 1) / 2 * width

    return scale


def spacing_legend(parts: list[str], x: float, y: float, s: dict[str, str], compact: bool = False) -> None:
    gap = 78 if compact else 96
    font_size = 10 if compact else 9.2
    parts.append(line(x, y, x + 24, y, "#93a4bb", 1.4))
    parts.append(text(x + 30, y + 4, s["legend_minmax"], font_size, 400, MUTED))
    x += gap
    parts.append(line(x, y, x + 24, y, BLUE, 7, opacity=0.35))
    parts.append(text(x + 30, y + 4, s["legend_band"], font_size, 400, MUTED))
    x += gap
    parts.append(circle(x + 8, y, 4, INK, WHITE, 1.4))
    parts.append(text(x + 18, y + 4, s["legend_median"], font_size, 400, MUTED))


def spacing_axis(parts: list[str], x0: float, width: float, y: float, s: dict[str, str], mobile: bool, lang: str) -> None:
    scale = deviation_scale(x0, width)
    tick_size = 10 if mobile else 9
    axis_size = 10 if mobile else 9.3
    parts.append(line(x0, y, x0 + width, y, GRID, 1))
    for tick in [-1, -0.5, 0, 0.5, 1]:
        x = scale(tick)
        parts.append(line(x, y, x, y + 5, GRID, 1))
        label = "0%" if tick == 0 else f"{tick:+g}%"
        if lang == "es":
            label = label.replace(".", ",")
        parts.append(text(x, y + (17 if mobile else 18), label, tick_size, 400, MUTED, "middle", MONO))
    parts.append(text(x0 + width / 2, y + (34 if mobile else 35), s["axis"], axis_size, 400, MUTED, "middle"))


def spacing_row_desktop(parts: list[str], row: dict[str, object], y: float, x0: float, width: float, lang: str) -> None:
    endpoint = str(row["endpoint"])
    color = ENDPOINT_COLORS[endpoint]
    scale = deviation_scale(x0, width)
    center = y + 18
    parts.append(text(28, y + 14, endpoint, 11.5, 750, INK, "start", MONO))
    parts.append(text(28, y + 31, f"{fmt(float(row['rate']), 0, lang)}/s · {spacing_strings(lang)['target']} {fmt(float(row['target_gap']), 0, lang)} ms", 9.3, 400, MUTED))
    parts.append(rect(x0, y, width, 36, PANEL, 7, GRID))
    parts.append(line(scale(0), y + 3, scale(0), y + 33, INK, 1, "3 3", 0.35))
    parts.append(line(scale(float(row["min"])), center, scale(float(row["max"])), center, "#73839b", 1.5))
    parts.append(line(scale(float(row["p5"])), center, scale(float(row["p95"])), center, color, 8, opacity=0.34))
    parts.append(line(scale(float(row["p25"])), center, scale(float(row["p75"])), center, color, 11, opacity=0.72))
    parts.append(circle(scale(float(row["median"])), center, 5, INK, WHITE, 1.5))
    median_label = f"{float(row['median']):+.3f}%"
    if lang == "es":
        median_label = median_label.replace(".", ",")
    parts.append(text(710, y + 14, median_label, 10.5, 800, color, "end", MONO))
    parts.append(text(710, y + 31, f"{row['rows']} {spacing_strings(lang)['gaps']}", 9, 400, MUTED, "end"))


def render_spacing_desktop(lang: str) -> str:
    s = spacing_strings(lang)
    width, height = 760, 420
    parts = header(width, height, s["title"])
    parts.extend(
        [
            text(28, 34, s["title"], 19, 800),
            text(28, 56, s["subtitle"].format(date=measured_at()), 11.5, 400, MUTED),
        ]
    )
    spacing_legend(parts, 28, 75, s)
    x0, chart_w = 210, 430
    y = 104
    for row in spacing_stats():
        spacing_row_desktop(parts, row, y, x0, chart_w, lang)
        y += 56
    spacing_axis(parts, x0, chart_w, 338, s, False, lang)
    parts.append(text(28, 404, s["source"], 9.5, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def spacing_row_mobile(parts: list[str], row: dict[str, object], y: float, x0: float, width: float, lang: str) -> None:
    endpoint = str(row["endpoint"])
    color = ENDPOINT_COLORS[endpoint]
    scale = deviation_scale(x0, width)
    center = y + 42
    parts.append(text(24, y, endpoint, 12, 750, INK, "start", MONO))
    median_label = f"{float(row['median']):+.3f}%"
    if lang == "es":
        median_label = median_label.replace(".", ",")
    parts.append(text(336, y, median_label, 11, 800, color, "end", MONO))
    parts.append(text(24, y + 16, f"{fmt(float(row['rate']), 0, lang)}/s · {spacing_strings(lang)['target']} {fmt(float(row['target_gap']), 0, lang)} ms · {row['rows']} {spacing_strings(lang)['gaps']}", 10, 400, MUTED))
    parts.append(rect(x0, y + 24, width, 36, PANEL, 7, GRID))
    parts.append(line(scale(0), y + 27, scale(0), y + 57, INK, 1, "3 3", 0.35))
    parts.append(line(scale(float(row["min"])), center, scale(float(row["max"])), center, "#73839b", 1.5))
    parts.append(line(scale(float(row["p5"])), center, scale(float(row["p95"])), center, color, 8, opacity=0.34))
    parts.append(line(scale(float(row["p25"])), center, scale(float(row["p75"])), center, color, 11, opacity=0.72))
    parts.append(circle(scale(float(row["median"])), center, 5, INK, WHITE, 1.5))


def render_spacing_mobile(lang: str) -> str:
    s = spacing_strings(lang)
    width, height = 360, 590
    parts = header(width, height, s["title_mobile_1"] + " " + s["title_mobile_2"])
    parts.extend(
        [
            text(22, 32, s["title_mobile_1"], 17, 800),
            text(22, 53, s["title_mobile_2"], 17, 800),
            text(22, 74, s["subtitle_mobile"].format(date=measured_at()), 10.8, 400, MUTED),
        ]
    )
    spacing_legend(parts, 28, 94, s, compact=True)
    x0, chart_w = 42, 276
    y = 124
    for row in spacing_stats():
        spacing_row_mobile(parts, row, y, x0, chart_w, lang)
        y += 91
    spacing_axis(parts, x0, chart_w, 508, s, True, lang)
    parts.append(text(22, 574, s["source_mobile"], 10, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def write_rows() -> list[dict[str, object]]:
    rows = []
    for row in read_csv("write-distribution.csv"):
        rows.append(
            {
                "user": row["user"],
                "cart_write": int(row["cart_write"]),
                "checkout_write": int(row["checkout_write"]),
                "total": int(row["total"]),
            }
        )
    return rows


def write_strings(lang: str) -> dict[str, str]:
    if lang == "es":
        return {
            "title": "{total} escrituras repartidas entre {users} usuarios de práctica",
            "title_mobile_1": "{total} escrituras",
            "title_mobile_2": "en {users} usuarios de práctica",
            "subtitle": "Estado real del servidor tras la suite · medido {date}",
            "subtitle_mobile": "Estado post-suite · {date}",
            "user": "usuario",
            "total": "total",
            "column_totals": "totales",
            "legend": "escrituras creadas por usuario y flujo",
            "legend_mobile": "escrituras por usuario/flujo",
            "source": "Fuente: evidence/write-distribution.csv · las claves únicas y conflictos se verifican en write-safety-proof.json",
            "source_mobile": "Fuente: evidence/write-distribution.csv",
        }
    return {
        "title": "{total} writes spread across {users} practice users",
        "title_mobile_1": "{total} writes",
        "title_mobile_2": "across {users} practice users",
        "subtitle": "Real server state after the suite · measured {date}",
        "subtitle_mobile": "Post-suite state · {date}",
        "user": "user",
        "total": "total",
        "column_totals": "totals",
        "legend": "created writes per user and flow",
        "legend_mobile": "created writes per user/flow",
        "source": "Source: evidence/write-distribution.csv · unique keys and conflicts are verified in write-safety-proof.json",
        "source_mobile": "Source: evidence/write-distribution.csv",
    }


HEAT_COLORS = ["#eef2f7", "#bfdbfe", "#60a5fa", "#2563eb", "#1e40af", "#172554"]


def heat_color(value: int) -> str:
    return HEAT_COLORS[min(value, len(HEAT_COLORS) - 1)]


def short_user(user: str) -> str:
    return user.replace("load.user", "user").split("@")[0]


def heat_text_color(value: int) -> str:
    return WHITE if value >= 3 else INK


def render_write_desktop(lang: str) -> str:
    rows = write_rows()
    s = write_strings(lang)
    total_writes = sum(int(row["total"]) for row in rows)
    width, height = 760, 540
    title = s["title"].format(total=total_writes, users=len(rows))
    parts = header(width, height, title)
    parts.extend(
        [
            text(28, 34, title, 19, 800),
            text(28, 56, s["subtitle"].format(date=measured_at()), 11.5, 400, MUTED),
            text(65, 91, s["user"], 9.5, 700, MUTED),
            text(285, 91, "cart_write", 10.5, 750, INK, "middle", MONO),
            text(435, 91, "checkout_write", 10.5, 750, INK, "middle", MONO),
            text(640, 91, s["total"], 9.5, 700, MUTED, "middle"),
        ]
    )
    y0, row_h = 104, 28
    centers = {"cart_write": 285, "checkout_write": 435}
    for index, row in enumerate(rows):
        y = y0 + index * row_h
        if index % 2 == 0:
            parts.append(rect(28, y - 3, 680, row_h - 1, "#fafbfd", 4))
        parts.append(text(48, y + 16, short_user(str(row["user"])), 10.2, 650, INK, "start", MONO))
        for key, center_x in centers.items():
            value = int(row[key])
            parts.append(rect(center_x - 45, y, 90, 22, heat_color(value), 5))
            parts.append(text(center_x, y + 15, value, 10.5, 800, heat_text_color(value), "middle", MONO))
        total = int(row["total"])
        parts.append(text(615, y + 15, total, 10.5, 800, INK, "end", MONO))
        parts.append(rect(628, y + 5, total * 10, 12, TEAL, 6, opacity=0.85))
    totals_y = y0 + len(rows) * row_h + 12
    cart_total = sum(int(row["cart_write"]) for row in rows)
    checkout_total = sum(int(row["checkout_write"]) for row in rows)
    parts.append(text(48, totals_y + 14, s["column_totals"], 10, 800, INK))
    parts.append(text(285, totals_y + 14, cart_total, 10.5, 800, BLUE, "middle", MONO))
    parts.append(text(435, totals_y + 14, checkout_total, 10.5, 800, BLUE, "middle", MONO))
    parts.append(text(615, totals_y + 14, total_writes, 10.5, 800, INK, "end", MONO))
    legend_y = totals_y + 36
    parts.append(text(48, legend_y + 4, s["legend"], 9.5, 400, MUTED))
    max_count = max(max(int(row["cart_write"]), int(row["checkout_write"])) for row in rows)
    for value in range(max_count + 1):
        x = 300 + value * 30
        parts.append(rect(x, legend_y - 7, 24, 15, heat_color(value), 4))
        parts.append(text(x + 12, legend_y + 4, value, 8.5, 700, heat_text_color(value), "middle", MONO))
    parts.append(text(28, 526, s["source"], 9.5, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_write_mobile(lang: str) -> str:
    rows = write_rows()
    s = write_strings(lang)
    total_writes = sum(int(row["total"]) for row in rows)
    width, height = 360, 610
    title = s["title_mobile_1"].format(total=total_writes, users=len(rows)) + " " + s["title_mobile_2"].format(total=total_writes, users=len(rows))
    parts = header(width, height, title)
    parts.extend(
        [
            text(22, 32, s["title_mobile_1"].format(total=total_writes, users=len(rows)), 17, 800),
            text(22, 53, s["title_mobile_2"].format(total=total_writes, users=len(rows)), 17, 800),
            text(22, 74, s["subtitle_mobile"].format(date=measured_at()), 10.8, 400, MUTED),
            text(44, 101, s["user"], 10.2, 700, MUTED),
            text(163, 101, "cart", 10.7, 750, INK, "middle", MONO),
            text(247, 101, "checkout", 10.7, 750, INK, "middle", MONO),
            text(326, 101, s["total"], 10.2, 700, MUTED, "middle"),
        ]
    )
    y0, row_h = 114, 30
    centers = {"cart_write": 163, "checkout_write": 247}
    for index, row in enumerate(rows):
        y = y0 + index * row_h
        if index % 2 == 0:
            parts.append(rect(20, y - 3, 320, row_h - 1, "#fafbfd", 4))
        parts.append(text(28, y + 16, short_user(str(row["user"])), 10.7, 650, INK, "start", MONO))
        for key, center_x in centers.items():
            value = int(row[key])
            parts.append(rect(center_x - 31, y, 62, 22, heat_color(value), 5))
            parts.append(text(center_x, y + 15, value, 11, 800, heat_text_color(value), "middle", MONO))
        parts.append(text(326, y + 15, int(row["total"]), 11, 800, INK, "middle", MONO))
    totals_y = y0 + len(rows) * row_h + 10
    cart_total = sum(int(row["cart_write"]) for row in rows)
    checkout_total = sum(int(row["checkout_write"]) for row in rows)
    parts.append(text(28, totals_y + 14, s["column_totals"], 10.7, 800, INK))
    parts.append(text(163, totals_y + 14, cart_total, 11, 800, BLUE, "middle", MONO))
    parts.append(text(247, totals_y + 14, checkout_total, 11, 800, BLUE, "middle", MONO))
    parts.append(text(326, totals_y + 14, total_writes, 11, 800, INK, "middle", MONO))
    legend_y = totals_y + 48
    parts.append(text(28, legend_y + 4, s["legend_mobile"], 10.2, 400, MUTED))
    max_count = max(max(int(row["cart_write"]), int(row["checkout_write"])) for row in rows)
    for value in range(max_count + 1):
        x = 225 + value * 20
        parts.append(rect(x, legend_y - 7, 17, 15, heat_color(value), 4))
        parts.append(text(x + 8.5, legend_y + 4, value, 9, 700, heat_text_color(value), "middle", MONO))
    parts.append(text(22, 594, s["source_mobile"], 10, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def write_file(name: str, content: str) -> None:
    OUT.mkdir(exist_ok=True)
    (OUT / name).write_text(content, encoding="utf-8", newline="\n")


def main() -> int:
    stats = spacing_stats()
    if len(stats) != 4:
        raise RuntimeError(f"expected 4 endpoint spacing series, got {len(stats)}")
    rows = write_rows()
    if len(rows) != 12:
        raise RuntimeError(f"expected 12 write users, got {len(rows)}")

    for lang in ["en", "es"]:
        suffix = "" if lang == "en" else ".es"
        write_file(f"load-testing-k6-start-spacing{suffix}.svg", render_spacing_desktop(lang))
        write_file(f"load-testing-k6-start-spacing-mobile{suffix}.svg", render_spacing_mobile(lang))
        write_file(f"load-testing-k6-write-distribution{suffix}.svg", render_write_desktop(lang))
        write_file(f"load-testing-k6-write-distribution-mobile{suffix}.svg", render_write_mobile(lang))
    print("rendered 8 evidence figures")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
