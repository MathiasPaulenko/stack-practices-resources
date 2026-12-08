"""Build the normalized connection-pooling evidence dataset and SVG visualizations."""
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
INPUT = RESULTS / "benchmark-results.jsonl"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def load_rows():
    if not INPUT.exists():
        raise SystemExit(f"missing {INPUT}")
    rows = {}
    for line in INPUT.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            rows[(row["client"], row["resource"], row["mode"])] = row
    return list(rows.values())


def svg_header(width, height, title, desc):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(desc)}</desc>',
        '<rect width="100%" height="100%" fill="#0f172a"/>',
    ]


def txt(x, y, content, size=12, fill="#cbd5e1", weight="400", anchor="start", family="Inter,Arial,sans-serif"):
    return f'<text x="{x}" y="{y}" fill="{fill}" font-family="{family}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(content))}</text>'


def comparisons(rows):
    by_key = {}
    for row in rows:
        by_key[(row["client"], row["resource"], row["mode"])] = row
    output = []
    for client in sorted({row["client"] for row in rows}):
        for resource in ["postgres", "mysql", "redis", "http"]:
            direct = by_key.get((client, resource, "direct"))
            pooled = by_key.get((client, resource, "pooled"))
            if not direct or not pooled:
                continue
            output.append({
                "client": client,
                "resource": resource,
                "direct_mean_ms": direct["mean_ms"],
                "pooled_mean_ms": pooled["mean_ms"],
                "latency_speedup": round(direct["mean_ms"] / pooled["mean_ms"], 2) if pooled["mean_ms"] else None,
                "direct_p95_ms": direct["p95_ms"],
                "pooled_p95_ms": pooled["p95_ms"],
                "direct_throughput": direct["throughput_ops_per_sec"],
                "pooled_throughput": pooled["throughput_ops_per_sec"],
                "direct_unique_connections": direct["unique_connection_ids"],
                "pooled_unique_connections": pooled["unique_connection_ids"],
                "connection_reduction": round(direct["unique_connection_ids"] / pooled["unique_connection_ids"], 1) if pooled["unique_connection_ids"] else None,
                "operations": direct["operations"],
                "concurrency": direct["concurrency"],
                "errors_direct": direct["errors"],
                "errors_pooled": pooled["errors"],
            })
    return output


def build_summary(rows, comps):
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "environment": {
            "postgres": "postgres:16.11",
            "mysql": "mysql:8.4.7",
            "redis": "redis:8.2.2",
            "python_client": "python:3.12.12-slim",
            "node_client": "node:22.14.0-slim",
            "network": "same Docker bridge network",
        },
        "methodology": {
            "operations_per_run": rows[0]["operations"] if rows else None,
            "concurrency": rows[0]["concurrency"] if rows else None,
            "pool_size": rows[0]["concurrency"] if rows else None,
            "measurement": "operation latency includes connect+query+close in direct mode and acquire+query+release in pooled mode",
        },
        "measurements": rows,
        "comparisons": comps,
    }
    write(RESULTS / "evidence-summary.json", json.dumps(summary, indent=2))

    lines = [
        "| Client | Resource | Direct mean | Pooled/shared mean | Speedup | Direct IDs | Pooled/shared IDs |",
        "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for item in comps:
        lines.append(
            f"| {item['client']} | {item['resource']} | {item['direct_mean_ms']:.3f}ms | "
            f"{item['pooled_mean_ms']:.3f}ms | {item['latency_speedup']}x | "
            f"{item['direct_unique_connections']} | {item['pooled_unique_connections']} |"
        )
    write(RESULTS / "evidence-summary.md", "\n".join(lines) + "\n")


def impact_chart(comps, lang="en", mobile=False):
    width = 640 if mobile else 1180
    row_h = 82 if mobile else 58
    height = 145 + row_h * len(comps) + (34 if mobile else 0)
    labels = {
        "en": {
            "title": "Measured cost of one connection per operation",
            "mobile_title": "Connection reuse, measured",
            "subtitle": "240 operations · concurrency 12 · same Docker network · PostgreSQL 16.11, MySQL 8.4.7, Redis 8.2.2 · 2026-12-07",
            "mobile_subtitle": "240 ops · concurrency 12 · same Docker network · 2026-12-07",
            "direct": "direct",
            "pooled": "pooled/shared",
            "foot": "Log scale. IDs are distinct backend/server connection identifiers observed during the measured run.",
        },
        "es": {
            "title": "Costo medido de una conexión por operación",
            "mobile_title": "Reutilización de conexiones, medida",
            "subtitle": "240 operaciones · concurrencia 12 · misma red Docker · PostgreSQL 16.11, MySQL 8.4.7, Redis 8.2.2 · 2026-12-07",
            "mobile_subtitle": "240 operaciones · concurrencia 12 · misma red Docker · 2026-12-07",
            "direct": "directo",
            "pooled": "pool/compartida",
            "foot": "Escala logarítmica. Los IDs son identificadores distintos de conexión observados durante la corrida medida.",
        },
    }[lang]
    title = labels["mobile_title"] if mobile else labels["title"]
    subtitle = labels["mobile_subtitle"] if mobile else labels["subtitle"]
    parts = svg_header(width, height, title, "Horizontal bar chart comparing direct connection setup with pooled reuse on a log scale.")
    parts.append(txt(24, 38, title, 23 if mobile else 25, "#f8fafc", "700"))
    parts.append(txt(24, 63, subtitle, 11 if mobile else 13, "#94a3b8"))

    values = [v for item in comps for v in (item["direct_mean_ms"], item["pooled_mean_ms"]) if v]
    min_v = max(0.05, min(values) * 0.75)
    max_v = max(values) * 1.35
    left = 150 if mobile else 205
    right = width - (42 if mobile else 120)
    top = 100

    def sx(value):
        return left + ((math.log10(value) - math.log10(min_v)) / (math.log10(max_v) - math.log10(min_v))) * (right - left)

    for tick in [0.1, 0.5, 1, 2, 5, 10, 20, 50]:
        if min_v <= tick <= max_v:
            x = sx(tick)
            parts.append(f'<line x1="{x:.1f}" y1="{top-18}" x2="{x:.1f}" y2="{height-45}" stroke="#334155" stroke-width="1"/>')
            parts.append(txt(x, top - 25, f"{tick:g}ms", 10, "#94a3b8", "400", "middle"))

    legend_y = 82
    parts.append(f'<rect x="{width-250}" y="{legend_y-13}" width="12" height="12" rx="2" fill="#fb7185"/>')
    parts.append(txt(width - 233, legend_y - 2, labels["direct"], 11, "#cbd5e1"))
    parts.append(f'<rect x="{width-145}" y="{legend_y-13}" width="12" height="12" rx="2" fill="#38bdf8"/>')
    parts.append(txt(width - 128, legend_y - 2, labels["pooled"], 11, "#cbd5e1"))

    y = top
    for item in comps:
        group = f"{item['client']} · {item['resource']}"
        parts.append(txt(24, y + 24, group, 12 if mobile else 13, "#e2e8f0", "700"))
        bar_h = 12 if mobile else 14
        direct_x2 = sx(item["direct_mean_ms"])
        pooled_x2 = sx(item["pooled_mean_ms"])
        parts.append(f'<rect x="{left}" y="{y}" width="{max(1, direct_x2-left):.1f}" height="{bar_h}" rx="3" fill="#fb7185"/>')
        parts.append(f'<rect x="{left}" y="{y+bar_h+7}" width="{max(1, pooled_x2-left):.1f}" height="{bar_h}" rx="3" fill="#38bdf8"/>')
        direct_label = f"{item['direct_mean_ms']:.2f}ms · {item['direct_unique_connections']} IDs"
        pooled_label = f"{item['pooled_mean_ms']:.2f}ms · {item['pooled_unique_connections']} IDs"
        if mobile:
            parts.append(txt(right, y + 11, direct_label, 10, "#fda4af", "400", "end"))
            parts.append(txt(right, y + bar_h * 2 + 18, pooled_label, 10, "#7dd3fc", "400", "end"))
            parts.append(txt(24, y + bar_h * 2 + 45, f"{item['latency_speedup']}x faster · {item['connection_reduction']}x fewer backend connections", 10, "#a7f3d0"))
        else:
            parts.append(txt(direct_x2 + 8, y + 11, direct_label, 11, "#fda4af"))
            parts.append(txt(pooled_x2 + 8, y + bar_h * 2 + 7, pooled_label, 11, "#7dd3fc"))
            parts.append(txt(width - 32, y + 25, f"{item['latency_speedup']}x / {item['connection_reduction']}x", 12, "#a7f3d0", "700", "end"))
        y += row_h

    parts.append(txt(24, height - 18, labels["foot"], 11, "#94a3b8"))
    parts.append("</svg>")
    return "\n".join(parts)


def churn_chart(lang="en", mobile=False):
    churn_path = RESULTS / "churn-evidence.json"
    if not churn_path.exists():
        return None
    churn = json.loads(churn_path.read_text(encoding="utf-8"))
    runs = {run["mode"]: run for run in churn.get("runs", [])}
    direct = runs.get("direct", {}).get("cumulative_distinct_backends") or []
    pooled = runs.get("pooled", {}).get("cumulative_distinct_backends") or []
    if len(direct) < 5 or len(pooled) < 5:
        return None
    labels = {
        "en": {
            "title": "Distinct PostgreSQL backends opened, cumulative",
            "mobile_title": "Backends opened, cumulative",
            "subtitle": "cumulative distinct backend pids by operation completion · 240 operations · concurrency 12 · python psycopg3",
            "mobile_subtitle": "distinct backend pids · 240 ops · concurrency 12",
            "direct": "direct — one connection per operation",
            "pooled": "pooled — pool of 12",
            "foot": "Direct mode keeps opening fresh backends all the way to 240; the pool reuses the same 12 from start to finish.",
            "mobile_foot": "Direct opens 240 backends; the pool reuses the same 12.",
            "axis": "distinct backends opened",
        },
        "es": {
            "title": "Backends distintos de PostgreSQL abiertos, acumulado",
            "mobile_title": "Backends abiertos, acumulado",
            "subtitle": "pids backend distintos acumulados por completion de operación · 240 operaciones · concurrencia 12 · python psycopg3",
            "mobile_subtitle": "pids backend distintos · 240 operaciones · concurrencia 12",
            "direct": "directo — una conexión por operación",
            "pooled": "pool — conjunto de 12",
            "foot": "El modo directo sigue abriendo backends frescos hasta 240; el pool reutiliza los mismos 12 de principio a fin.",
            "mobile_foot": "Directo abre 240 backends; el pool reutiliza los mismos 12.",
            "axis": "backends distintos abiertos",
        },
    }[lang]
    width = 640 if mobile else 1180
    height = 470 if mobile else 520
    title = labels["mobile_title"] if mobile else labels["title"]
    subtitle = labels["mobile_subtitle"] if mobile else labels["subtitle"]
    foot = labels["mobile_foot"] if mobile else labels["foot"]
    parts = svg_header(width, height, title, "Time series of PostgreSQL backend connections during direct versus pooled benchmark runs.")
    parts.append(txt(24, 38, title, 20 if mobile else 24, "#f8fafc", "700"))
    parts.append(txt(24, 62, subtitle, 10 if mobile else 12, "#94a3b8"))

    left = 60 if mobile else 80
    right = width - (30 if mobile else 60)
    top = 105
    bottom = height - 95
    max_t = max(direct[-1][0], pooled[-1][0]) * 1.04
    max_c = max(max(count for _t, count in direct), max(count for _t, count in pooled)) + 2

    def sx(t):
        return left + (t / max_t) * (right - left)

    def sy(count):
        return bottom - (count / max_c) * (bottom - top)

    for frac in [0, 0.25, 0.5, 0.75, 1.0]:
        x = left + frac * (right - left)
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{bottom}" stroke="#1e293b" stroke-width="1"/>')
        parts.append(txt(x, bottom + 20, f"{max_t*frac:.0f}ms", 10, "#94a3b8", "400", "middle"))
    step = max(1, int(round(max_c / 6 / 10.0)) * 10) or 1
    for count in range(0, int(max_c) + 1, step):
        y = sy(count)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="#1e293b" stroke-width="1"/>')
        parts.append(txt(left - 8, y + 4, count, 10, "#94a3b8", "400", "end"))

    def path_for(timeline):
        points = " ".join(f"{sx(t):.1f},{sy(c):.1f}" for t, c in timeline)
        return points

    parts.append(f'<polyline points="{path_for(direct)}" fill="none" stroke="#fb7185" stroke-width="2.2"/>')
    parts.append(f'<polyline points="{path_for(pooled)}" fill="none" stroke="#38bdf8" stroke-width="2.2"/>')

    legend_y = 86
    if mobile:
        parts.append(f'<rect x="{left}" y="{legend_y-11}" width="12" height="3" fill="#fb7185"/>')
        parts.append(txt(left + 18, legend_y - 6, labels["direct"], 10, "#cbd5e1"))
        parts.append(f'<rect x="{left}" y="{legend_y+9}" width="12" height="3" fill="#38bdf8"/>')
        parts.append(txt(left + 18, legend_y + 14, labels["pooled"], 10, "#7dd3fc"))
    else:
        parts.append(f'<rect x="{width-520}" y="{legend_y-11}" width="12" height="3" fill="#fb7185"/>')
        parts.append(txt(width - 502, legend_y - 6, labels["direct"], 11, "#cbd5e1"))
        parts.append(f'<rect x="{width-250}" y="{legend_y-11}" width="12" height="3" fill="#38bdf8"/>')
        parts.append(txt(width - 232, legend_y - 6, labels["pooled"], 11, "#7dd3fc"))

    peak = max(count for _t, count in direct)
    parts.append(txt(sx(direct[-1][0]) - 6, sy(peak) - 8, f"peak {peak}", 10, "#fda4af", "400", "end"))
    parts.append(txt(sx(pooled[-1][0]) + 6, sy(12) - 8, "flat 12", 10, "#7dd3fc"))
    parts.append(txt(24, height - 22, foot, 10 if mobile else 11, "#94a3b8"))
    parts.append("</svg>")
    return "\n".join(parts)


def waterfall_chart(lang="en", mobile=False):
    path = RESULTS / "python-exhaustion.json"
    if not path.exists():
        return None
    scenarios = json.loads(path.read_text(encoding="utf-8"))
    block_true = next((item for item in scenarios if "pool_block=true" in item.get("scenario", "")), None)
    block_false = next((item for item in scenarios if "pool_block=false" in item.get("scenario", "")), None)
    if not block_true or not block_false or not block_true.get("requests") or not block_false.get("requests"):
        return None
    labels = {
        "en": {
            "title": "Six 1.2s requests through a two-connection urllib3 pool",
            "mobile_title": "urllib3 pool_block, measured",
            "subtitle": "per-request start/end measured in the exhaustion demo · pool_maxsize=2 · concurrency=6",
            "mobile_subtitle": "measured start/end per request · pool_maxsize=2 · 6 requests",
            "true": "pool_block=true — requests serialize across 2 sockets",
            "false": "pool_block=false — urllib3 opens 6 sockets and the limit evaporates",
            "foot": "Color identifies the backend connection id. Blocking is slower for the caller but keeps the connection budget; not blocking is faster by breaking it.",
        },
        "es": {
            "title": "Seis requests de 1.2s a través de un pool urllib3 de dos conexiones",
            "mobile_title": "urllib3 pool_block, medido",
            "subtitle": "inicio/fin medido por request en la demo de agotamiento · pool_maxsize=2 · concurrencia=6",
            "mobile_subtitle": "inicio/fin medido por request · pool_maxsize=2 · 6 requests",
            "true": "pool_block=true — las requests se serializan en 2 sockets",
            "false": "pool_block=false — urllib3 abre 6 sockets y el límite se evapora",
            "foot": "El color identifica el connection id backend. Bloquear es más lento para el caller pero respeta el presupuesto de conexiones; no bloquear es más rápido rompiéndolo.",
        },
    }[lang]
    width = 640 if mobile else 1180
    panel_h = 150 if mobile else 170
    height = 150 + panel_h * 2 + (50 if mobile else 30)
    title = labels["mobile_title"] if mobile else labels["title"]
    subtitle = labels["mobile_subtitle"] if mobile else labels["subtitle"]
    parts = svg_header(width, height, title, "Waterfall of six concurrent slow requests through a size-two HTTP connection pool, comparing blocking and non-blocking modes.")
    parts.append(txt(24, 38, title, 19 if mobile else 24, "#f8fafc", "700"))
    parts.append(txt(24, 62, subtitle, 10 if mobile else 12, "#94a3b8"))

    palette = ["#38bdf8", "#fb7185", "#a7f3d0", "#fbbf24", "#c4b5fd", "#f472b6"]
    max_t = max(block_true["wall_ms"], block_false["wall_ms"]) * 1.03
    left = 30 if mobile else 40
    right = width - (30 if mobile else 60)

    def sx(t):
        return left + (t / max_t) * (right - left)

    for tick_ms in range(0, int(max_t) + 1, 600):
        x = sx(tick_ms)
        parts.append(f'<line x1="{x:.1f}" y1="95" x2="{x:.1f}" y2="{height-55}" stroke="#1e293b" stroke-width="1"/>')
        parts.append(txt(x, height - 40, f"{tick_ms/1000:.1f}s", 10, "#94a3b8", "400", "middle"))

    def panel(item, top_y, caption):
        parts.append(txt(left, top_y - 8, caption, 12 if mobile else 13, "#e2e8f0", "700"))
        lane_h = (panel_h - 30) / 6
        ordered_ids = sorted({row["connection_id"] for row in item["requests"]})
        color_for = {connection_id: palette[index % len(palette)] for index, connection_id in enumerate(ordered_ids)}
        for row in item["requests"]:
            lane = row["index"]
            y = top_y + lane * lane_h
            x1 = sx(row["start_ms"])
            x2 = sx(row["end_ms"])
            parts.append(f'<rect x="{x1:.1f}" y="{y:.1f}" width="{max(2, x2-x1):.1f}" height="{lane_h*0.62:.1f}" rx="3" fill="{color_for[row["connection_id"]]}"/>')
        wall_x = sx(item["wall_ms"])
        parts.append(f'<line x1="{wall_x:.1f}" y1="{top_y-4}" x2="{wall_x:.1f}" y2="{top_y + panel_h - 24}" stroke="#f8fafc" stroke-width="1.4" stroke-dasharray="4 4"/>')
        parts.append(txt(wall_x + 6, top_y + 12, f"wall {item['wall_ms']:.0f}ms", 10, "#f8fafc"))

    panel(block_true, 130, labels["true"])
    panel(block_false, 130 + panel_h + 18, labels["false"])
    if not mobile:
        parts.append(txt(24, height - 12, labels["foot"], 11, "#94a3b8"))
    parts.append("</svg>")
    return "\n".join(parts)


def java_run_svg(lang="en"):
    path = RESULTS / "java-run.txt"
    if not path.exists():
        return None
    lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    keep = [line for line in lines if any(key in line for key in [
        "postgres backend pid", "hikari saturation", "t=", "active=", "completed=", "http status",
    ])]
    if len(keep) < 5:
        return None
    width, height = 1100, 430
    title = "HikariCP saturation captured through HikariPoolMXBean" if lang == "en" else "Saturación de HikariCP capturada con HikariPoolMXBean"
    subtitle = (
        "real output · maximumPoolSize=4 · 8 concurrent tasks · pg_sleep(1s) · compose network"
        if lang == "en" else
        "salida real · maximumPoolSize=4 · 8 tareas concurrentes · pg_sleep(1s) · red compose"
    )
    parts = svg_header(width, height, title, "Terminal-style rendering of the real Java example output showing HikariCP pool metrics under contention.")
    parts.append(txt(24, 38, title, 23, "#f8fafc", "700"))
    parts.append(txt(24, 62, subtitle, 12, "#94a3b8"))
    parts.append('<rect x="22" y="82" width="1056" height="315" rx="12" fill="#020617" stroke="#334155"/>')
    y = 116
    for line in keep[:14]:
        color = "#a7f3d0" if line.startswith(("postgres", "completed", "http")) else "#cbd5e1"
        if line.startswith("hikari"):
            color = "#7dd3fc"
        parts.append(txt(44, y, line[:140], 14, color, "400", "start", "Consolas,monospace"))
        y += 22
    parts.append("</svg>")
    return "\n".join(parts)


def terminal_svg(lang="en"):
    bench = (RESULTS / "benchmark-terminal.txt").read_text(encoding="utf-8") if (RESULTS / "benchmark-terminal.txt").exists() else ""
    lines = [line for line in bench.splitlines() if line.startswith(("python ", "node   "))][:16]
    if not lines and INPUT.exists():
        rows = load_rows()
        lines = [
            f"{row['client']:<7} {row['resource']:<8} {row['mode']:<6} mean={row['mean_ms']}ms p95={row['p95_ms']}ms "
            f"throughput={row['throughput_ops_per_sec']}ops/s unique_connections={row['unique_connection_ids']} errors={row['errors']}"
            for row in rows
        ][:16]
    exhaustion_lines = []
    for name in ["python-exhaustion.txt", "node-exhaustion.txt"]:
        path = RESULTS / name
        if path.exists():
            for line in path.read_text(encoding="utf-8").splitlines():
                if any(key in line for key in ["errors:", "error_types:", "unique_connection_ids:", "wall_ms:", "third_checkout:"]):
                    exhaustion_lines.append(line.strip())
    selected = lines[:10] + ["", "$ exhaustion demos"] + exhaustion_lines[:8]
    selected = selected[:24]
    width, height = 1100, 620
    title = "Captured benchmark and exhaustion output" if lang == "en" else "Salida capturada del benchmark y del agotamiento"
    parts = svg_header(width, height, title, "Terminal-style rendering of measured stdout excerpts from the reproducible lab.")
    parts.append(txt(24, 38, title, 23, "#f8fafc", "700"))
    parts.append(txt(24, 62, "stdout excerpts · generated from the real lab output files" if lang == "en" else "extractos de stdout · generado desde los archivos reales del laboratorio", 12, "#94a3b8"))
    parts.append('<rect x="22" y="82" width="1056" height="505" rx="12" fill="#020617" stroke="#334155"/>')
    y = 112
    for line in selected:
        color = "#a7f3d0" if line.startswith(("python", "node")) else "#cbd5e1"
        if line.startswith("$"):
            color = "#7dd3fc"
        parts.append(txt(44, y, line[:150], 13, color, "400", "start", "Consolas,monospace"))
        y += 20
    parts.append("</svg>")
    return "\n".join(parts)


def main():
    rows = load_rows()
    comps = comparisons(rows)
    if len(comps) < 8:
        raise SystemExit(f"expected at least 8 client/resource comparisons, got {len(comps)}")
    build_summary(rows, comps)
    write(RESULTS / "pooling-measured-impact.svg", impact_chart(comps, "en", False))
    write(RESULTS / "pooling-measured-impact-mobile.svg", impact_chart(comps, "en", True))
    write(RESULTS / "pooling-measured-impact.es.svg", impact_chart(comps, "es", False))
    write(RESULTS / "pooling-measured-impact-mobile.es.svg", impact_chart(comps, "es", True))
    write(RESULTS / "pooling-terminal-output.svg", terminal_svg("en"))
    write(RESULTS / "pooling-terminal-output.es.svg", terminal_svg("es"))
    for lang in ["en", "es"]:
        suffix = "" if lang == "en" else ".es"
        for mobile in [False, True]:
            mobile_suffix = "-mobile" if mobile else ""
            churn = churn_chart(lang, mobile)
            if churn:
                write(RESULTS / f"pooling-connection-churn{mobile_suffix}{suffix}.svg", churn)
            waterfall = waterfall_chart(lang, mobile)
            if waterfall:
                write(RESULTS / f"pooling-http-waterfall{mobile_suffix}{suffix}.svg", waterfall)
        java_svg = java_run_svg(lang)
        if java_svg:
            write(RESULTS / f"pooling-java-run{suffix}.svg", java_svg)
    print(f"built evidence for {len(comps)} comparisons")


if __name__ == "__main__":
    main()
