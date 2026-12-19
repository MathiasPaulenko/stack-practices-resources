#!/usr/bin/env python3
"""Render the measured etcd read-latency probe as bilingual SVG charts."""

from __future__ import annotations

import argparse
import html
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
CARD = "#f7f9fc"
GREEN = "#0f766e"
AMBER = "#d97706"
BLUE = "#2563eb"
WHITE = "#ffffff"

LABELS = {
    "en": {
        "title": "The healthy-network cost of a linearizable etcd read",
        "subtitle": "Paired reads against the same three-node lab: the stronger read costs more before any partition happens",
        "leader": "leader",
        "follower": "follower",
        "linearizable": "linearizable",
        "serializable": "serializable",
        "axis": "milliseconds per read · lower is cheaper",
        "overhead": "Median follower overhead: +{delta:.2f} ms ({ratio:.1f}×)",
        "shape": "line p05–p95 · box p25–p75 · vertical mark p50 · end tick p99",
        "method": "Paired alternating reads, {samples} per mode per member after {warmup} warmup pairs. One keep-alive HTTP connection per member inside cap_etcdnet. Local Docker evidence, not a production benchmark.",
        "footer": "Measured {date} · etcd 3.5.16 · raw CSV/JSON in the companion repository",
    },
    "es": {
        "title": "El coste de una lectura linearizable de etcd con red sana",
        "subtitle": "Lecturas emparejadas contra el mismo laboratorio de tres nodos: la lectura fuerte cuesta más antes de cualquier partición",
        "leader": "líder",
        "follower": "follower",
        "linearizable": "linearizable",
        "serializable": "serializable",
        "axis": "milisegundos por lectura · más bajo es más barato",
        "overhead": "Sobrecoste mediano en followers: +{delta:.2f} ms ({ratio:.1f}×)",
        "shape": "línea p05–p95 · caja p25–p75 · marca vertical p50 · tick final p99",
        "method": "Lecturas alternadas por pares, {samples} por modo y miembro tras {warmup} pares de calentamiento. Una conexión HTTP keep-alive por miembro dentro de cap_etcdnet. Evidencia Docker local, no un benchmark de producción.",
        "footer": "Medido el {date} · etcd 3.5.16 · CSV/JSON crudos en el repositorio companion",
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


def load_summary(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def fmt_ms(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".")


def tick_step(max_value: float) -> float:
    if max_value <= 1.6:
        return 0.2
    if max_value <= 4:
        return 0.5
    return 1.0


def render(data: dict, lang: str, mobile: bool) -> str:
    labels = LABELS[lang]
    stats = data["stats"]
    metadata = data["metadata"]
    insights = data["insights"]
    width = 390 if mobile else 780
    margin = 18 if mobile else 24
    chart_x0 = 112 if mobile else 184
    chart_right = width - margin
    plot_right = chart_right - (28 if mobile else 36)
    chart_width = plot_right - chart_x0
    max_value = max(float(row["p99_ms"]) for row in stats)
    step = tick_step(max_value)
    x_max = math.ceil(max_value / step) * step
    if x_max <= max_value:
        x_max += step

    def sx(value: float) -> float:
        return chart_x0 + (value / x_max) * chart_width

    members = sorted({str(row["member"]) for row in stats})
    row_gap = 31 if mobile else 33
    group_gap = 18 if mobile else 20
    group_header = 21 if mobile else 22
    group_height = group_header + row_gap * 2 + group_gap
    chart_y0 = 142 if mobile else 128
    chart_height = group_height * len(members) - group_gap + 34

    footer_method = labels["method"].format(samples=metadata["samples_per_mode_per_member"], warmup=metadata["warmup_pairs_per_member"])
    footer = labels["footer"].format(date=metadata["measured_at"][:10])
    footer_lines = wrap_text(f"{footer_method} {footer}", 66 if mobile else 126)
    footer_line_height = 14 if mobile else 16
    footer_y = chart_y0 + chart_height + 30
    height = int(footer_y + len(footer_lines) * footer_line_height + 12)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(labels["title"])}</title>',
        f'<desc id="desc">{esc(labels["subtitle"])}</desc>',
        f'<rect width="{width}" height="{height}" fill="{WHITE}"/>',
    ]

    title_lines = wrap_text(labels["title"], 43 if mobile else 90)
    for index, line in enumerate(title_lines):
        parts.append(text(margin, 28 + index * (18 if mobile else 23), line, 16.5 if mobile else 20, 760))
    title_end = 28 + (len(title_lines) - 1) * (18 if mobile else 23)

    subtitle_lines = wrap_text(labels["subtitle"], 68 if mobile else 116)
    subtitle_y = title_end + (20 if mobile else 23)
    for index, line in enumerate(subtitle_lines):
        parts.append(text(margin, subtitle_y + index * (14 if mobile else 16), line, 10.8 if mobile else 12.5, 400, MUTED))
    subtitle_end = subtitle_y + (len(subtitle_lines) - 1) * (14 if mobile else 16)

    delta = insights.get("follower_median_delta_ms")
    ratio = insights.get("follower_median_ratio")
    if delta is not None and ratio is not None:
        overhead = labels["overhead"].format(delta=float(delta), ratio=float(ratio))
        parts.append(text(margin, subtitle_end + (23 if mobile else 25), overhead, 11.5 if mobile else 13, 760, AMBER))

    legend_y = chart_y0 - 15
    parts.append(f'<line x1="{margin}" y1="{legend_y}" x2="{margin + 22}" y2="{legend_y}" stroke="{AMBER}" stroke-width="4"/>')
    parts.append(text(margin + 28, legend_y + 4, labels["linearizable"], 10.4 if mobile else 11.5, 650, INK))
    lx = margin + (105 if mobile else 125)
    parts.append(f'<line x1="{lx}" y1="{legend_y}" x2="{lx + 22}" y2="{legend_y}" stroke="{GREEN}" stroke-width="4"/>')
    parts.append(text(lx + 28, legend_y + 4, labels["serializable"], 10.4 if mobile else 11.5, 650, INK))
    shape_x = lx + (112 if mobile else 130)
    if not mobile:
        parts.append(text(shape_x, legend_y + 4, labels["shape"], 10.2, 400, MUTED))

    parts.append(f'<rect x="{margin}" y="{chart_y0}" width="{width - margin * 2}" height="{chart_height}" rx="12" fill="{CARD}" stroke="{GRID}"/>')

    plot_top = chart_y0 + 20
    plot_bottom = chart_y0 + chart_height - 30
    tick = 0.0
    while tick <= x_max + 0.0001:
        x = sx(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{plot_top}" x2="{x:.1f}" y2="{plot_bottom}" stroke="{GRID}" stroke-width="1"/>')
        tick += step

    lookup = {(str(row["member"]), str(row["mode"])): row for row in stats}
    y = chart_y0 + 18
    for member_index, member in enumerate(members):
        linear = lookup[(member, "linearizable")]
        role = str(linear["role"])
        role_label = labels[role]
        header = f"{member} · {role_label}"
        parts.append(text(margin + 12, y + 13, header, 10.8 if mobile else 12, 720))
        rows = [("linearizable", linear, AMBER), ("serializable", lookup[(member, "serializable")], GREEN)]
        for row_index, (mode, row, color) in enumerate(rows):
            ry = y + group_header + row_index * row_gap + 10
            parts.append(text(chart_x0 - 9, ry + 4, labels[mode], 9.8 if mobile else 11, 650, color, "end"))
            p05 = float(row["p05_ms"])
            p25 = float(row["p25_ms"])
            p50 = float(row["p50_ms"])
            p75 = float(row["p75_ms"])
            p95 = float(row["p95_ms"])
            p99 = float(row["p99_ms"])
            mean = float(row["mean_ms"])
            parts.append(f'<line x1="{sx(p05):.1f}" y1="{ry:.1f}" x2="{sx(p95):.1f}" y2="{ry:.1f}" stroke="{color}" stroke-width="2.2" opacity="0.72"/>')
            parts.append(f'<rect x="{sx(p25):.1f}" y="{ry - 8:.1f}" width="{max(1.5, sx(p75) - sx(p25)):.1f}" height="16" rx="4" fill="{color}" opacity="0.82"/>')
            parts.append(f'<line x1="{sx(p50):.1f}" y1="{ry - 9:.1f}" x2="{sx(p50):.1f}" y2="{ry + 9:.1f}" stroke="{WHITE}" stroke-width="2"/>')
            parts.append(f'<circle cx="{sx(mean):.1f}" cy="{ry:.1f}" r="3" fill="{WHITE}" stroke="{color}" stroke-width="1.8"/>')
            parts.append(f'<line x1="{sx(p99):.1f}" y1="{ry - 7:.1f}" x2="{sx(p99):.1f}" y2="{ry + 7:.1f}" stroke="{color}" stroke-width="2"/>')
            parts.append(text(sx(p99) + 5, ry + 3.5, fmt_ms(p50), 9.2 if mobile else 10.2, 650, MUTED))
        y += group_height

    axis_y = chart_y0 + chart_height - 18
    parts.append(f'<line x1="{chart_x0}" y1="{axis_y}" x2="{plot_right}" y2="{axis_y}" stroke="{MUTED}" stroke-width="1.2"/>')
    tick = 0.0
    while tick <= x_max + 0.0001:
        x = sx(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{axis_y - 4}" x2="{x:.1f}" y2="{axis_y + 4}" stroke="{MUTED}" stroke-width="1"/>')
        parts.append(text(x, axis_y + 16, fmt_ms(tick), 9.2 if mobile else 10, 400, MUTED, "middle"))
        tick += step
    parts.append(text((chart_x0 + plot_right) / 2, axis_y + (31 if mobile else 32), labels["axis"], 9.7 if mobile else 10.8, 500, MUTED, "middle"))

    for index, line in enumerate(footer_lines):
        parts.append(text(margin, footer_y + index * footer_line_height, line, 9.5 if mobile else 10.5, 400, MUTED))

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=None, help="Latency summary JSON")
    parser.add_argument("--output-dir", type=Path, default=RESULTS)
    args = parser.parse_args()

    input_path = args.input
    if input_path is None:
        candidates = sorted(RESULTS.glob("etcd-read-latency-*.json"))
        if not candidates:
            raise RuntimeError("no etcd-read-latency-*.json found")
        input_path = candidates[-1]
    data = load_summary(input_path)
    args.output_dir.mkdir(parents=True, exist_ok=True)

    for lang in ["en", "es"]:
        for mobile in [False, True]:
            suffix = ".es" if lang == "es" else ""
            mobile_suffix = "-mobile" if mobile else ""
            name = f"cap-etcd-read-latency{mobile_suffix}{suffix}.svg"
            (args.output_dir / name).write_text(render(data, lang, mobile), encoding="utf-8")
            print(f"wrote {args.output_dir / name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
