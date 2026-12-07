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
    print(f"built evidence for {len(comps)} comparisons")


if __name__ == "__main__":
    main()
