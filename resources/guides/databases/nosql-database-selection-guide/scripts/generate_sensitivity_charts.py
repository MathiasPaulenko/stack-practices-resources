#!/usr/bin/env python3
"""Generate the cost-sensitivity tornado SVGs for the NoSQL selection guide.

Reads results/cost-sensitivity.json (produced by cost-model/sensitivity.py) and draws
one horizontal bar per input variant around the baseline on-demand cost. The chart
quantifies the guide's claim that the crossover points move with concrete inputs.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def esc(value):
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt_money(value, lang):
    text = f"${value:,.2f}"
    return text if lang == "en" else text.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_input(value, unit, lang):
    if unit == "fraction":
        pct = f"{value * 100:g}%"
        return pct if lang == "en" else pct.replace(".", ",")
    if unit == "KB":
        text = f"{value:g} KB"
        return text if lang == "en" else text.replace(".", ",")
    text = f"{value:,} GB"
    return text if lang == "en" else text.replace(",", ".")


def tornado_chart(data, mobile=False, lang="en"):
    width, height = (360, 560) if mobile else (780, 440)
    left, right = (150, 60) if mobile else (210, 76)
    top, bottom = (150, 60) if mobile else (104, 58)
    plot_w, plot_h = width - left - right, height - top - bottom

    baseline = data["baseline"]["on_demand_total"]
    mobile_labels = {
        "en": {
            "average_item_kb": "item size",
            "gsi_projected_item_kb": "GSI projection",
            "strong_read_fraction": "strong reads",
            "storage_gb": "storage",
        },
        "es": {
            "average_item_kb": "tamaño item",
            "gsi_projected_item_kb": "proyección GSI",
            "strong_read_fraction": "lecturas fuertes",
            "storage_gb": "storage",
        },
    }[lang]
    rows = []
    for scenario in data["scenarios"]:
        label = mobile_labels[scenario["id"]] if mobile else (scenario["label_en"] if lang == "en" else scenario["label_es"])
        for direction in ["low", "high"]:
            variant = scenario[direction]
            rows.append({
                "group": scenario["id"],
                "label": label,
                "input": fmt_input(variant["input_value"], scenario["unit"], lang),
                "total": variant["on_demand_total"],
                "direction": direction,
            })

    max_x = max(row["total"] for row in rows) * 1.04
    min_x = 0.0

    def x(value):
        return left + ((value - min_x) / (max_x - min_x)) * plot_w

    labels = {
        "en": {
            "title": "Which inputs move the DynamoDB cost model",
            "titleMobile": "What moves the cost",
            "subtitle": "One input changed at a time; everything else frozen at the example envelope",
            "subtitleMobile": "One input at a time · rest frozen",
            "baseline": f"baseline {fmt_money(baseline, lang)}/month",
            "x": "modeled on-demand USD/month",
        },
        "es": {
            "title": "Qué inputs mueven el modelo de coste de DynamoDB",
            "titleMobile": "Qué mueve el coste",
            "subtitle": "Un input modificado cada vez; el resto del envelope de ejemplo queda fijo",
            "subtitleMobile": "Un input cada vez · resto fijo",
            "baseline": f"base {fmt_money(baseline, lang)}/mes",
            "x": "USD/mes on-demand modelados",
        },
    }[lang]

    fs = 10.5 if mobile else 10
    row_h = plot_h / len(rows)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<title>{esc(labels["title"])}</title>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="30" y="25" font-family="Arial,sans-serif" font-size="18" font-weight="700" fill="#111827">{esc(labels["titleMobile"] if mobile else labels["title"])}</text>',
        f'<text x="30" y="44" font-family="Arial,sans-serif" font-size="11" fill="#4b5563">{esc(labels["subtitleMobile"] if mobile else labels["subtitle"])}</text>',
    ]

    base_x = x(baseline)
    parts.append(f'<line x1="{base_x:.1f}" x2="{base_x:.1f}" y1="{top-6}" y2="{top+plot_h}" stroke="#111827" stroke-width="1.4" stroke-dasharray="4 3"/>')
    legend_y = 66 if mobile else 64
    parts.append(f'<line x1="30" x2="52" y1="{legend_y-4}" y2="{legend_y-4}" stroke="#111827" stroke-width="1.4" stroke-dasharray="4 3"/>')
    parts.append(f'<text x="58" y="{legend_y}" font-family="Arial,sans-serif" font-size="{11 if mobile else 10.5}" fill="#111827">{esc(labels["baseline"])}</text>')

    tick = 0.0
    while tick <= max_x:
        gx = x(tick)
        parts.append(f'<line x1="{gx:.1f}" x2="{gx:.1f}" y1="{top}" y2="{top+plot_h}" stroke="#f3f4f6"/>')
        parts.append(f'<text x="{gx:.1f}" y="{top+plot_h+18}" text-anchor="middle" font-family="Arial,sans-serif" font-size="{fs}" fill="#6b7280">${tick:,.0f}</text>')
        tick += 200.0
    parts.append(f'<text x="{left+plot_w/2}" y="{height-14}" text-anchor="middle" font-family="Arial,sans-serif" font-size="{11.5 if mobile else 11}" fill="#374151">{esc(labels["x"])}</text>')

    previous_group = None
    for idx, row in enumerate(rows):
        cy = top + row_h * idx + row_h / 2
        bar_top = cy - row_h * 0.28
        bar_h = row_h * 0.56
        total = row["total"]
        color = "#059669" if total <= baseline else "#dc2626"
        x0, x1 = sorted([base_x, x(total)])
        parts.append(f'<rect x="{x0:.1f}" y="{bar_top:.1f}" width="{max(1.0, x1-x0):.1f}" height="{bar_h:.1f}" fill="{color}" fill-opacity="0.85"/>')

        if mobile:
            group_label = row["label"] if row["group"] != previous_group or row["direction"] == "high" else ""
            if group_label:
                parts.append(f'<text x="{left-8}" y="{cy-4:.1f}" text-anchor="end" font-family="Arial,sans-serif" font-size="{fs}" fill="#374151">{esc(group_label)}</text>')
                parts.append(f'<text x="{left-8}" y="{cy+9:.1f}" text-anchor="end" font-family="Arial,sans-serif" font-size="{fs}" fill="#6b7280">{esc(row["input"])}</text>')
            else:
                parts.append(f'<text x="{left-8}" y="{cy+3.5:.1f}" text-anchor="end" font-family="Arial,sans-serif" font-size="{fs}" fill="#6b7280">{esc(row["input"])}</text>')
        else:
            group_label = row["label"] if row["group"] != previous_group or row["direction"] == "high" else "·"
            label_text = f'{group_label} {row["input"]}' if group_label == "·" else f'{group_label} · {row["input"]}'
            parts.append(f'<text x="{left-8}" y="{cy+3.5:.1f}" text-anchor="end" font-family="Arial,sans-serif" font-size="{fs}" fill="#374151">{esc(label_text)}</text>')

        outside_x = x(total) + 5 if total >= baseline else x(total) - 5
        anchor = "start" if total >= baseline else "end"
        parts.append(f'<text x="{outside_x:.1f}" y="{cy+3.5:.1f}" text-anchor="{anchor}" font-family="Arial,sans-serif" font-size="{fs}" font-weight="600" fill="#111827">{esc(fmt_money(total, lang))}</text>')
        previous_group = row["group"]

    parts.append('</svg>')
    return "\n".join(parts)


def main():
    data = json.loads((RESULTS / "cost-sensitivity.json").read_text(encoding="utf-8"))
    for lang in ["en", "es"]:
        for mobile in [False, True]:
            suffix = "mobile" if mobile else "desktop"
            lang_suffix = ".es" if lang == "es" else ""
            path = RESULTS / f"cost-sensitivity-{suffix}{lang_suffix}.svg"
            path.write_text(tornado_chart(data, mobile=mobile, lang=lang), encoding="utf-8")
            print(f"wrote {path}")


if __name__ == "__main__":
    main()
