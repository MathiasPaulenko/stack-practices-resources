#!/usr/bin/env python3
"""Generate small SVG charts from the measured JSON files."""

import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def esc(value):
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def svg_line_chart(rows, mobile, lang):
    width, height = (430, 430) if mobile else (760, 400)
    left, right, top, bottom = (64, 20, 48, 68) if mobile else (72, 30, 46, 62)
    plot_w, plot_h = width - left - right, height - top - bottom
    xs = [r["eventsEmbedded"] for r in rows]
    series = [
        ("embedded", "#d97706", [r["embeddedUpdate"]["medianMs"] for r in rows]),
        ("referenced", "#2563eb", [r["referencedUpdate"]["medianMs"] for r in rows]),
    ]
    min_log_x = math.log10(min(xs))
    max_log_x = math.log10(max(xs))
    max_y = max(max(vals) for _, _, vals in series) * 1.2

    def x(v):
        scaled = (math.log10(v) - min_log_x) / (max_log_x - min_log_x)
        return left + 15 + scaled * (plot_w - 30)

    def y(v):
        return top + plot_h - (v / max_y) * plot_h

    labels = {
        "en": {
            "title": "Embedded order events make writes cost more",
            "titleMobile": "Embedding raises write cost",
            "subtitle": "Median client-measured update time; local MongoDB 8.0 container, 15 repetitions; log event-count axis",
            "subtitleMobile": "MongoDB 8.0 local · 15 repetitions · log event axis",
            "x": "events already embedded in the order document",
            "y": "median update (ms)",
            "embedded": "embedded array + counter",
            "referenced": "event insert + counter",
        },
        "es": {
            "title": "Los eventos embebidos encarecen la escritura",
            "titleMobile": "Embeber encarece la escritura",
            "subtitle": "Mediana de update medida en cliente; MongoDB 8.0 local, 15 repeticiones; eje de eventos logarítmico",
            "subtitleMobile": "MongoDB 8.0 local · 15 repeticiones · eje log",
            "x": "eventos ya embebidos en el documento",
            "y": "update mediano (ms)",
            "embedded": "array embebido + contador",
            "referenced": "insert de evento + contador",
        },
    }[lang]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<title>{esc(labels["title"])}</title>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{left}" y="24" font-family="Arial,sans-serif" font-size="18" font-weight="700" fill="#111827">{esc(labels["titleMobile"] if mobile else labels["title"])}</text>',
        f'<text x="{left}" y="42" font-family="Arial,sans-serif" font-size="11" fill="#4b5563">{esc(labels["subtitleMobile"] if mobile else labels["subtitle"])}</text>',
    ]
    for frac in [0, 0.25, 0.5, 0.75, 1]:
        yy = top + plot_h * frac
        val = max_y * (1 - frac)
        parts.append(f'<line x1="{left}" x2="{width-right}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="#e5e7eb"/>')
        parts.append(f'<text x="{left-8}" y="{yy+4:.1f}" text-anchor="end" font-family="Arial,sans-serif" font-size="10" fill="#6b7280">{val:.2f}</text>')
    for v in xs:
        parts.append(f'<text x="{x(v):.1f}" y="{height-42}" text-anchor="middle" font-family="Arial,sans-serif" font-size="10" fill="#6b7280">{v}</text>')
    parts.append(f'<text x="{left+plot_w/2}" y="{height-14}" text-anchor="middle" font-family="Arial,sans-serif" font-size="11" fill="#374151">{esc(labels["x"])}</text>')
    parts.append(f'<text transform="translate(15 {top+plot_h/2}) rotate(-90)" text-anchor="middle" font-family="Arial,sans-serif" font-size="11" fill="#374151">{esc(labels["y"])}</text>')

    legend_positions = []
    if mobile:
        legend_positions = [(left, 64), (left, 82)]
    else:
        legend_positions = [(left, 64), (left + 220, 64)]

    for (name, color, vals), (lx, legend_y) in zip(series, legend_positions):
        points = " ".join(f"{x(xv):.1f},{y(yv):.1f}" for xv, yv in zip(xs, vals))
        parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5"/>')
        for xv, yv in zip(xs, vals):
            parts.append(f'<circle cx="{x(xv):.1f}" cy="{y(yv):.1f}" r="3.5" fill="{color}"/>')
        parts.append(f'<line x1="{lx}" x2="{lx+22}" y1="{legend_y}" y2="{legend_y}" stroke="{color}" stroke-width="3"/>')
        parts.append(f'<text x="{lx+27}" y="{legend_y+4}" font-family="Arial,sans-serif" font-size="11" fill="#374151">{esc(labels[name])}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def svg_bar_chart(rows, mobile, lang):
    width, height = (430, 390) if mobile else (720, 370)
    left, right, top, bottom = 78, 26, 50, 66
    plot_w, plot_h = width - left - right, height - top - bottom
    max_y = max(r["meanBytesPerKey"] for r in rows) * 1.2
    labels = {
        "en": {
            "title": "Redis reservation keys: memory is part of the schema",
            "titleMobile": "Redis memory is part of the schema",
            "subtitle": "MEMORY USAGE per cart key; Redis 8.2 local, 1,000 keys per model",
            "subtitleMobile": "Redis 8.2 local · MEMORY USAGE · 1,000 keys/model",
            "y": "mean bytes per key",
            "names": {"json-string": "JSON string", "hash-items-json": "hash + items JSON"},
        },
        "es": {
            "title": "Claves de reserva en Redis: la memoria forma parte del esquema",
            "titleMobile": "La memoria forma parte del esquema",
            "subtitle": "MEMORY USAGE por clave de carrito; Redis 8.2 local, 1.000 claves por modelo",
            "subtitleMobile": "Redis 8.2 local · MEMORY USAGE · 1.000 claves/modelo",
            "y": "bytes medios por clave",
            "names": {"json-string": "string JSON", "hash-items-json": "hash + items JSON"},
        },
    }[lang]
    colors = ["#dc2626", "#2563eb"]
    bar_slot = plot_w / len(rows)
    bar_w = min(150 if not mobile else 110, bar_slot * 0.48)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<title>{esc(labels["title"])}</title>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{left}" y="24" font-family="Arial,sans-serif" font-size="18" font-weight="700" fill="#111827">{esc(labels["titleMobile"] if mobile else labels["title"])}</text>',
        f'<text x="{left}" y="42" font-family="Arial,sans-serif" font-size="11" fill="#4b5563">{esc(labels["subtitleMobile"] if mobile else labels["subtitle"])}</text>',
    ]
    for frac in [0, 0.25, 0.5, 0.75, 1]:
        yy = top + plot_h * frac
        val = max_y * (1 - frac)
        parts.append(f'<line x1="{left}" x2="{width-right}" y1="{yy:.1f}" y2="{yy:.1f}" stroke="#e5e7eb"/>')
        parts.append(f'<text x="{left-8}" y="{yy+4:.1f}" text-anchor="end" font-family="Arial,sans-serif" font-size="10" fill="#6b7280">{val:.0f}</text>')
    for idx, row in enumerate(rows):
        center = left + bar_slot * (idx + 0.5)
        bh = (row["meanBytesPerKey"] / max_y) * plot_h
        x = center - bar_w / 2
        y = top + plot_h - bh
        name = labels["names"][row["model"]]
        parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w}" height="{bh:.1f}" rx="4" fill="{colors[idx]}"/>')
        parts.append(f'<text x="{center:.1f}" y="{y-7:.1f}" text-anchor="middle" font-family="Arial,sans-serif" font-size="12" font-weight="700" fill="#111827">{row["meanBytesPerKey"]:.0f}</text>')
        parts.append(f'<text x="{center:.1f}" y="{height-38}" text-anchor="middle" font-family="Arial,sans-serif" font-size="11" fill="#374151">{esc(name)}</text>')
    parts.append(f'<text transform="translate(18 {top+plot_h/2}) rotate(-90)" text-anchor="middle" font-family="Arial,sans-serif" font-size="11" fill="#374151">{esc(labels["y"])}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def write(name, content):
    path = RESULTS / name
    path.write_text(content, encoding="utf-8")
    print(f"wrote {path}")


def main():
    mongo = json.loads((RESULTS / "mongodb-embedding.json").read_text(encoding="utf-8"))
    redis_rows = json.loads((RESULTS / "redis-memory.json").read_text(encoding="utf-8"))["rows"]
    for lang in ["en", "es"]:
        for mobile in [False, True]:
            suffix = "mobile" if mobile else "desktop"
            lang_suffix = ".es" if lang == "es" else ""
            write(f"mongodb-embedded-events-{suffix}{lang_suffix}.svg", svg_line_chart(mongo["rows"], mobile, lang))
            write(f"redis-memory-by-design-{suffix}{lang_suffix}.svg", svg_bar_chart(redis_rows, mobile, lang))


if __name__ == "__main__":
    main()
