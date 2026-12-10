#!/usr/bin/env python3
"""Generate small SVG charts from the measured JSON files."""

import json
import math
import textwrap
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


def svg_read_shape_chart(rows, mobile, lang):
    width, height = (430, 520) if mobile else (760, 430)
    left, right, top, bottom = (64, 20, 132, 72) if mobile else (72, 30, 104, 64)
    plot_w, plot_h = width - left - right, height - top - bottom
    xs = [r["eventsEmbedded"] for r in rows]
    series = [
        ("embeddedFull", "#d97706", None, [r["embeddedFullRead"]["medianMs"] for r in rows]),
        ("embeddedRecent", "#d97706", "6 4", [r["embeddedRecentRead"]["medianMs"] for r in rows]),
        ("referencedFull", "#2563eb", None, [r["referencedFullRead"]["medianMs"] for r in rows]),
        ("referencedRecent", "#2563eb", "6 4", [r["referencedRecentRead"]["medianMs"] for r in rows]),
    ]
    min_log_x = math.log10(min(xs))
    max_log_x = math.log10(max(xs))
    max_y = max(max(vals) for _, _, _, vals in series) * 1.15

    def x(v):
        scaled = (math.log10(v) - min_log_x) / (max_log_x - min_log_x)
        return left + 15 + scaled * (plot_w - 30)

    def y(v):
        return top + plot_h - (v / max_y) * plot_h

    labels = {
        "en": {
            "title": "Read shape decides what separation costs",
            "titleMobile": "Read shape changes the cost",
            "subtitle": "Median client-measured read time; local MongoDB 8.0 container, 15 repetitions; log event-count axis",
            "subtitleMobile": "MongoDB 8.0 local · 15 repetitions · log event axis",
            "x": "events already embedded in the order document",
            "y": "median read (ms)",
            "embeddedFull": "embedded full document" if not mobile else "embedded full",
            "embeddedRecent": "embedded $slice last 20" if not mobile else "embedded last 20",
            "referencedFull": "referenced all events" if not mobile else "referenced all",
            "referencedRecent": "referenced last 20" if not mobile else "referenced last 20",
        },
        "es": {
            "title": "La forma de lectura decide qué cuesta separar",
            "titleMobile": "La lectura cambia el coste",
            "subtitle": "Mediana de lectura medida en cliente; MongoDB 8.0 local, 15 repeticiones; eje de eventos logarítmico",
            "subtitleMobile": "MongoDB 8.0 local · 15 repeticiones · eje log",
            "x": "eventos ya embebidos en el documento",
            "y": "lectura mediana (ms)",
            "embeddedFull": "documento embebido completo" if not mobile else "embebido completo",
            "embeddedRecent": "$slice embebido últimos 20" if not mobile else "embebido últimos 20",
            "referencedFull": "referenciado con todos los eventos" if not mobile else "referenciado todo",
            "referencedRecent": "referenciado últimos 20" if not mobile else "referenciado últimos 20",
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
        parts.append(f'<text x="{left-8}" y="{yy+4:.1f}" text-anchor="end" font-family="Arial,sans-serif" font-size="10" fill="#6b7280">{val:.1f}</text>')
    for v in xs:
        parts.append(f'<text x="{x(v):.1f}" y="{height-44}" text-anchor="middle" font-family="Arial,sans-serif" font-size="10" fill="#6b7280">{v}</text>')
    parts.append(f'<text x="{left+plot_w/2}" y="{height-16}" text-anchor="middle" font-family="Arial,sans-serif" font-size="11" fill="#374151">{esc(labels["x"])}</text>')
    parts.append(f'<text transform="translate(15 {top+plot_h/2}) rotate(-90)" text-anchor="middle" font-family="Arial,sans-serif" font-size="11" fill="#374151">{esc(labels["y"])}</text>')

    if mobile:
        legend_positions = [(left, 62), (left + 190, 62), (left, 84), (left + 190, 84)]
    else:
        legend_positions = [(left, 62), (left + 245, 62), (left, 84), (left + 245, 84)]

    for (name, color, dash, vals), (lx, legend_y) in zip(series, legend_positions):
        points = " ".join(f"{x(xv):.1f},{y(yv):.1f}" for xv, yv in zip(xs, vals))
        dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
        parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.5"{dash_attr}/>')
        for xv, yv in zip(xs, vals):
            parts.append(f'<circle cx="{x(xv):.1f}" cy="{y(yv):.1f}" r="3.2" fill="{color}"/>')
        parts.append(f'<line x1="{lx}" x2="{lx+22}" y1="{legend_y}" y2="{legend_y}" stroke="{color}" stroke-width="3"{dash_attr}/>')
        parts.append(f'<text x="{lx+27}" y="{legend_y+4}" font-family="Arial,sans-serif" font-size="10.5" fill="#374151">{esc(labels[name])}</text>')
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


def svg_cassandra_evidence(data, mobile, lang):
    width = 430 if mobile else 760
    font_size = 7.8 if mobile else 10
    line_height = 14 if mobile else 17
    max_chars = 72 if mobile else 110
    labels = {
        "en": {
            "title": "Cassandra enforces the partition boundary",
            "subtitle": "Real cqlsh capture · Cassandra 5.0 container · bounded read vs partition-key range",
            "subtitleMobile": "cqlsh capture · Cassandra 5.0 · bounded vs unbounded",
            "schema": "schema key shape",
            "valid": "bounded read: order + day + timestamp",
            "invalid": "anti-pattern: range on partition-key day",
            "transcript": "raw transcript: results/cassandra-query-validation.txt",
        },
        "es": {
            "title": "Cassandra exige el límite de la partición",
            "subtitle": "Captura real de cqlsh · contenedor Cassandra 5.0 · lectura acotada vs rango en la clave",
            "subtitleMobile": "captura cqlsh · Cassandra 5.0 · acotada vs no acotada",
            "schema": "forma de la clave del esquema",
            "valid": "lectura acotada: pedido + día + timestamp",
            "invalid": "antipatrón: rango sobre day de la clave",
            "transcript": "transcripción cruda: results/cassandra-query-validation.txt",
        },
    }[lang]

    commands = {c["label"]: c for c in data["commands"]}
    describe_lines = [line.strip() for line in commands["describe"]["stdout"].splitlines() if "PRIMARY KEY" in line]
    primary_key = describe_lines[0] if describe_lines else "PRIMARY KEY ((order_id, day), event_ts, event_id)"
    valid_output = [line.rstrip() for line in commands["valid bounded query"]["stdout"].splitlines() if line.strip()]
    invalid_error = commands["rejected partition-key range"]["stderr"].strip()
    valid_cql = [line.rstrip() for line in commands["valid bounded query"]["cql"].splitlines() if line.strip()]
    invalid_cql = [line.rstrip() for line in commands["rejected partition-key range"]["cql"].splitlines() if line.strip()]

    prompt = "#93c5fd"
    sql = "#c4b5fd"
    output = "#e5e7eb"
    success = "#86efac"
    error = "#fca5a5"
    muted = "#94a3b8"
    lines = [
        (f"$ cqlsh # {labels['schema']}", prompt),
        (primary_key, "#fbbf24"),
        ("", muted),
        (f"$ cqlsh # {labels['valid']}", prompt),
    ]
    lines.extend((line, sql) for line in valid_cql)
    lines.extend((line, success if line.startswith("(") else output) for line in valid_output)
    lines.extend([
        ("", muted),
        (f"$ cqlsh # {labels['invalid']}", prompt),
    ])
    lines.extend((line, sql) for line in invalid_cql)
    for wrapped in textwrap.wrap(invalid_error, width=max_chars, break_long_words=False, break_on_hyphens=False):
        lines.append((wrapped, error))
    lines.extend([("", muted), (f"# {labels['transcript']}", muted)])

    terminal_top = 64
    terminal_header = 38
    terminal_padding_bottom = 16
    height = int(terminal_top + terminal_header + len(lines) * line_height + terminal_padding_bottom)
    terminal_bottom = height - 8
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<title>{esc(labels["title"])}</title>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="24" y="24" font-family="Arial,sans-serif" font-size="18" font-weight="700" fill="#111827">{esc(labels["title"])}</text>',
        f'<text x="24" y="43" font-family="Arial,sans-serif" font-size="11" fill="#4b5563">{esc(labels["subtitleMobile"] if mobile else labels["subtitle"])}</text>',
        f'<rect x="16" y="{terminal_top}" width="{width-32}" height="{terminal_bottom-terminal_top}" rx="10" fill="#0f172a"/>',
        f'<circle cx="34" cy="{terminal_top+17}" r="4" fill="#ef4444"/>',
        f'<circle cx="48" cy="{terminal_top+17}" r="4" fill="#f59e0b"/>',
        f'<circle cx="62" cy="{terminal_top+17}" r="4" fill="#22c55e"/>',
        f'<text x="{width-24}" y="{terminal_top+21}" text-anchor="end" font-family="Arial,sans-serif" font-size="10" fill="#94a3b8">cqlsh</text>',
    ]
    y = terminal_top + terminal_header + 8
    for text, color in lines:
        if text:
            parts.append(f'<text x="28" y="{y}" font-family="Consolas,Menlo,monospace" font-size="{font_size}" fill="{color}">{esc(text)}</text>')
        y += line_height
    parts.append("</svg>")
    return "\n".join(parts)


def write(name, content):
    path = RESULTS / name
    path.write_text(content, encoding="utf-8")
    print(f"wrote {path}")


def main():
    mongo = json.loads((RESULTS / "mongodb-embedding.json").read_text(encoding="utf-8"))
    read_shapes = json.loads((RESULTS / "mongodb-read-shapes.json").read_text(encoding="utf-8"))
    redis_rows = json.loads((RESULTS / "redis-memory.json").read_text(encoding="utf-8"))["rows"]
    cassandra_path = RESULTS / "cassandra-query-validation.json"
    cassandra = json.loads(cassandra_path.read_text(encoding="utf-8")) if cassandra_path.exists() else None
    for lang in ["en", "es"]:
        for mobile in [False, True]:
            suffix = "mobile" if mobile else "desktop"
            lang_suffix = ".es" if lang == "es" else ""
            write(f"mongodb-embedded-events-{suffix}{lang_suffix}.svg", svg_line_chart(mongo["rows"], mobile, lang))
            write(f"mongodb-read-shapes-{suffix}{lang_suffix}.svg", svg_read_shape_chart(read_shapes["rows"], mobile, lang))
            write(f"redis-memory-by-design-{suffix}{lang_suffix}.svg", svg_bar_chart(redis_rows, mobile, lang))
            if cassandra and not cassandra.get("skipped"):
                write(f"cassandra-query-validation-{suffix}{lang_suffix}.svg", svg_cassandra_evidence(cassandra, mobile, lang))


if __name__ == "__main__":
    main()
