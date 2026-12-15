#!/usr/bin/env python3
"""Generate SVG charts for the NoSQL selection guide from results/cost-report.json."""

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def esc(value):
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt_writes(value, lang):
    if value >= 1_000_000_000:
        return f"{value / 1_000_000_000:g}B" if lang == "en" else f"{value / 1_000_000_000:g} mil M"
    return f"{value / 1_000_000:g}M" if lang == "en" else f"{value / 1_000_000:g} M"


def cost_chart(report, mobile=False, lang="en"):
    width, height = (360, 520) if mobile else (780, 440)
    left, right, top, bottom = (68, 34, 156, 76) if mobile else (74, 28, 92, 66)
    plot_w, plot_h = width - left - right, height - top - bottom
    rows = report["write_volume_sweep"]
    xs = [row["writes_per_month"] for row in rows]

    series = [
        ("ondemand", "#2563eb", None, [r["dynamodb_on_demand"] for r in rows]),
        ("provisioned", "#059669", None, [r["dynamodb_provisioned_average_plus_20pct"] for r in rows]),
        ("provisionedPeak", "#059669", "5 5", [r["dynamodb_provisioned_peak_sized_upper_bound"] for r in rows]),
        ("mongodb", "#d97706", None, [r["mongodb_atlas_m30"] for r in rows]),
        ("cassandra", "#dc2626", None, [r["cassandra_self_hosted_3xi4i_xlarge"] for r in rows]),
    ]
    max_y = max(max(vals) for _, _, _, vals in series) * 1.08
    min_log, max_log = math.log10(min(xs)), math.log10(max(xs))

    def x(value):
        scaled = (math.log10(value) - min_log) / (max_log - min_log)
        return left + scaled * plot_w

    def y(value):
        return top + plot_h - (value / max_y) * plot_h

    labels = {
        "en": {
            "title": "Database cost is a curve, not a price tag",
            "titleMobile": "Cost is a curve",
            "subtitle": "Modeled from the example envelope; prices retrieved 2026-12-15; labor and egress excluded",
            "subtitleMobile": "Example envelope · 2026-12-15 prices · labor excluded",
            "x": "logical writes per month (log scale)",
            "y": "modeled USD/month",
            "ondemand": "DynamoDB on-demand",
            "provisioned": "DynamoDB provisioned, avg +20%",
            "provisionedPeak": "DynamoDB peak-sized bound",
            "mongodb": "Atlas M30 example (fixed sizing)",
            "cassandra": "Cassandra 3×i4i.xlarge (fixed sizing)",
        },
        "es": {
            "title": "El coste de una base de datos es una curva, no una etiqueta",
            "titleMobile": "El coste es una curva",
            "subtitle": "Calculado con el envelope de ejemplo; precios consultados el 2026-12-15; sin labor ni egress",
            "subtitleMobile": "Envelope de ejemplo · precios 2026-12-15 · sin labor",
            "x": "escrituras lógicas por mes (escala log)",
            "y": "USD/mes modelados",
            "ondemand": "DynamoDB on-demand",
            "provisioned": "DynamoDB provisioned, media +20%",
            "provisionedPeak": "DynamoDB techo de pico",
            "mongodb": "Atlas M30 de ejemplo (tamaño fijo)",
            "cassandra": "Cassandra 3×i4i.xlarge (tamaño fijo)",
        },
    }[lang]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<title>{esc(labels["title"])}</title>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{left}" y="25" font-family="Arial,sans-serif" font-size="18" font-weight="700" fill="#111827">{esc(labels["titleMobile"] if mobile else labels["title"])}</text>',
        f'<text x="{left}" y="44" font-family="Arial,sans-serif" font-size="11" fill="#4b5563">{esc(labels["subtitleMobile"] if mobile else labels["subtitle"])}</text>',
    ]

    for frac in [0, 0.25, 0.5, 0.75, 1]:
        yy = top + plot_h * frac
        value = max_y * (1 - frac)
        parts.append(f'<line x1="{left}" x2="{width-right}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="#e5e7eb"/>')
        parts.append(f'<text x="{left-8}" y="{yy+4:.1f}" text-anchor="end" font-family="Arial,sans-serif" font-size="{10.5 if mobile else 10}" fill="#6b7280">${value:,.0f}</text>')

    mobile_tick_values = {10_000_000, 100_000_000, 300_000_000, 1_000_000_000, 5_000_000_000}
    for value in xs:
        xx = x(value)
        parts.append(f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{top}" y2="{top+plot_h}" stroke="#f3f4f6"/>')
        if not mobile or value in mobile_tick_values:
            parts.append(f'<text x="{xx:.1f}" y="{height-43}" text-anchor="middle" font-family="Arial,sans-serif" font-size="{10.5 if mobile else 10}" fill="#6b7280">{esc(fmt_writes(value, lang))}</text>')

    parts.append(f'<text x="{left+plot_w/2}" y="{height-14}" text-anchor="middle" font-family="Arial,sans-serif" font-size="{11.5 if mobile else 11}" fill="#374151">{esc(labels["x"])}</text>')
    parts.append(f'<text transform="translate(16 {top+plot_h/2}) rotate(-90)" text-anchor="middle" font-family="Arial,sans-serif" font-size="{11.5 if mobile else 11}" fill="#374151">{esc(labels["y"])}</text>')

    if mobile:
        legend_positions = [(left, 66), (left, 84), (left, 102), (left, 120), (left, 138)]
    else:
        legend_positions = [(left, 62), (left + 240, 62), (left + 505, 62), (left, 82), (left + 240, 82)]

    for (name, color, dash, values), (lx, ly) in zip(series, legend_positions):
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        points = " ".join(f"{x(xv):.1f},{y(yv):.1f}" for xv, yv in zip(xs, values))
        parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5"{dash_attr}/>')
        for xv, yv in zip(xs, values):
            parts.append(f'<circle cx="{x(xv):.1f}" cy="{y(yv):.1f}" r="3" fill="{color}"/>')
        parts.append(f'<line x1="{lx}" x2="{lx+22}" y1="{ly}" y2="{ly}" stroke="{color}" stroke-width="3"{dash_attr}/>')
        parts.append(f'<text x="{lx+27}" y="{ly+4}" font-family="Arial,sans-serif" font-size="{11 if mobile else 10.5}" fill="#374151">{esc(labels[name])}</text>')

    example_x = x(report["input_envelope"]["demand"]["logical_writes_per_month"])
    parts.append(f'<line x1="{example_x:.1f}" x2="{example_x:.1f}" y1="{top}" y2="{top+plot_h}" stroke="#111827" stroke-width="1.2" stroke-dasharray="3 4"/>')
    marker = "example envelope" if lang == "en" else "envelope de ejemplo"
    parts.append(f'<text x="{min(width-right-4, example_x+8):.1f}" y="{top+14}" font-family="Arial,sans-serif" font-size="{10.5 if mobile else 10}" fill="#111827">{esc(marker)}</text>')
    parts.append('</svg>')
    return "\n".join(parts)


def main():
    report = json.loads((RESULTS / "cost-report.json").read_text(encoding="utf-8"))
    for lang in ["en", "es"]:
        for mobile in [False, True]:
            suffix = "mobile" if mobile else "desktop"
            lang_suffix = ".es" if lang == "es" else ""
            path = RESULTS / f"cost-crossover-{suffix}{lang_suffix}.svg"
            path.write_text(cost_chart(report, mobile=mobile, lang=lang), encoding="utf-8")
            print(f"wrote {path}")


if __name__ == "__main__":
    main()
