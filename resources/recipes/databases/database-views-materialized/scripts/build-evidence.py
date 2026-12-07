"""Build the measured database-views dataset and SVG evidence visualizations."""
import json
import math
import re
import time
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def load(name):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def write(path, text):
    path.write_text(text, encoding="utf-8")


def wrap(text, width):
    words = str(text).split()
    lines, line = [], ""
    for word in words:
        if len(line) + len(word) + 1 > width and line:
            lines.append(line)
            line = word
        else:
            line = f"{line} {word}".strip()
    if line:
        lines.append(line)
    return lines or [""]


def svg_header(width, height, title, desc):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(title)}</title>',
        f'<desc id="desc">{escape(desc)}</desc>',
        '<rect width="100%" height="100%" fill="#0f172a"/>',
    ]


def txt(x, y, content, size=12, fill="#cbd5e1", weight="400", anchor="start"):
    return f'<text x="{x}" y="{y}" fill="{fill}" font-family="Inter,Arial,sans-serif" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}">{escape(str(content))}</text>'


def build_refresh_timeline(pg):
    blocking = next(r for r in pg["refreshes"] if not r["concurrently"])
    concurrent = next(r for r in pg["refreshes"] if r["concurrently"])

    def chart(width, height, mobile=False):
        parts = svg_header(
            width,
            height,
            "PostgreSQL refresh blocking measured with a concurrent reader",
            "Line chart comparing read latency while REFRESH MATERIALIZED VIEW runs with and without CONCURRENTLY.",
        )
        title = "PostgreSQL refresh: reader impact" if mobile else "What happens to readers during PostgreSQL refresh?"
        subtitle = "500k orders · PostgreSQL 16.16 · measured 2026-12-07" if mobile else "500k orders · 1M order items · PostgreSQL 16.16 container · measured 2026-12-07"
        parts.append(txt(24, 38, title, 24, "#f8fafc", "700"))
        parts.append(txt(24, 63, subtitle, 13, "#94a3b8"))
        panel_h = 165 if mobile else 285
        panels = [(blocking, "REFRESH MATERIALIZED VIEW", "#fb7185"), (concurrent, "REFRESH MATERIALIZED VIEW CONCURRENTLY", "#38bdf8")]
        y_positions = [100, 315] if mobile else [100, 100]
        x_positions = [35, 35] if mobile else [45, 625]
        chart_w = width - 80 if mobile else 520
        for idx, (item, label, color) in enumerate(panels):
            x, y = x_positions[idx], y_positions[idx]
            parts.append(f'<rect x="{x-12}" y="{y-25}" width="{chart_w+24}" height="{panel_h+48}" rx="12" fill="#1e293b"/>')
            parts.append(txt(x, y-6, label, 14, color, "700"))
            samples = item["reader_samples"]
            max_t = max(s["t_ms"] for s in samples)
            left, right, top, bottom = x + 38, x + chart_w - 12, y + 18, y + panel_h - 28

            def sx(v):
                return left + (v / max_t) * (right - left)

            def sy(v):
                # Log scale keeps the sub-millisecond baseline and the 792ms spike readable.
                lo, hi = math.log10(0.5), math.log10(1000)
                return bottom - ((math.log10(max(v, 0.5)) - lo) / (hi - lo)) * (bottom - top)

            for tick in [1, 10, 100, 1000]:
                yy = sy(tick)
                parts.append(f'<line x1="{left}" y1="{yy}" x2="{right}" y2="{yy}" stroke="#334155" stroke-width="1"/>')
                parts.append(txt(left - 7, yy + 4, f"{tick}ms", 10, "#94a3b8", "400", "end"))
            points = " ".join(f"{sx(s['t_ms']):.1f},{sy(s['read_ms']):.1f}" for s in samples)
            parts.append(f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
            max_read = item["reader_max_ms"]
            parts.append(txt(x + 10, y + panel_h + 16, f"refresh {item['refresh_ms']:.0f}ms · max read {max_read:.1f}ms · no reader errors", 11, "#e2e8f0"))
        foot = "Log scale. Blocking refresh stalled one reader; CONCURRENTLY stayed at baseline." if mobile else "Log scale. The blocking run had one read waiting almost the full refresh; CONCURRENTLY kept reads at baseline."
        parts.append(txt(24, height - 18, foot, 12, "#94a3b8"))
        parts.append("</svg>")
        return "\n".join(parts)

    write(RESULTS / "dbviews-refresh-timeline.svg", chart(1180, 500, False))
    write(RESULTS / "dbviews-refresh-timeline-mobile.svg", chart(640, 555, True))


def build_write_chart(pg, mysql, sqlserver):
    rows = [
        {
            "engine": "PostgreSQL materialized view",
            "ratio": pg["write_with_matview_ms"] / pg["write_without_matview_ms"],
            "note": "maintenance deferred to refresh",
            "color": "#38bdf8",
        },
        {
            "engine": "SQL Server indexed view",
            "ratio": sqlserver["write_ratio"],
            "note": "maintained synchronously",
            "color": "#f59e0b",
        },
        {
            "engine": "MySQL trigger summary",
            "ratio": mysql["trigger_write_ratio"],
            "note": "optional near-real-time variant",
            "color": "#fb7185",
        },
    ]

    def chart(width, height, mobile=False):
        parts = svg_header(
            width,
            height,
            "Write cost of maintaining precomputed database results",
            "Bar chart comparing write time with and without the maintained result object in each measured database.",
        )
        subtitle = "Ratio = write time with maintained result / without it · measured 2026-12-07" if mobile else "Same batch shape · ratio = write time with maintained result / without it · measured 2026-12-07"
        parts.append(txt(24, 38, "Who pays on the write path?", 24, "#f8fafc", "700"))
        parts.append(txt(24, 63, subtitle, 13, "#94a3b8"))
        max_ratio = 2.2
        if mobile:
            y = 105
            for row in rows:
                bar_w = (width - 240) * min(row["ratio"], max_ratio) / max_ratio
                parts.append(f'<rect x="20" y="{y}" width="{width-40}" height="112" rx="12" fill="#1e293b"/>')
                parts.append(txt(38, y + 30, row["engine"], 16, "#f8fafc", "700"))
                parts.append(f'<rect x="38" y="{y+50}" width="{bar_w}" height="24" rx="5" fill="{row["color"]}"/>')
                parts.append(txt(38 + bar_w + 10, y + 68, f"{row['ratio']:.2f}x", 15, "#f8fafc", "700"))
                parts.append(txt(38, y + 94, row["note"], 12, "#94a3b8"))
                y += 128
        else:
            x0, y0, row_h = 330, 100, 82
            max_w = 680
            for i, row in enumerate(rows):
                y = y0 + i * row_h
                bar_w = max_w * min(row["ratio"], max_ratio) / max_ratio
                parts.append(txt(x0 - 18, y + 25, row["engine"], 15, "#f8fafc", "700", "end"))
                parts.append(f'<rect x="{x0}" y="{y}" width="{bar_w}" height="34" rx="6" fill="{row["color"]}"/>')
                parts.append(txt(x0 + bar_w + 12, y + 23, f"{row['ratio']:.2f}x", 17, "#f8fafc", "700"))
                parts.append(txt(x0, y + 57, row["note"], 12, "#94a3b8"))
            for tick in [0.5, 1.0, 1.5, 2.0]:
                x = x0 + max_w * tick / max_ratio
                parts.append(f'<line x1="{x}" y1="95" x2="{x}" y2="{y0+2*row_h+45}" stroke="#334155"/>')
                parts.append(txt(x, height - 42, f"{tick:.1f}x", 11, "#94a3b8", "400", "middle"))
        foot = "PostgreSQL compares before/after matview creation; MySQL measures optional triggers." if mobile else "PostgreSQL measured the same insert batch before/after creating the matview; MySQL measures triggers, not the safer rebuild+swap default."
        parts.append(txt(24, height - 18, foot, 12, "#94a3b8"))
        parts.append("</svg>")
        return "\n".join(parts)

    write(RESULTS / "dbviews-write-cost.svg", chart(1180, 390, False))
    write(RESULTS / "dbviews-write-cost-mobile.svg", chart(640, 505, True))
    return rows


def build_matrix(pg, mysql, sqlserver):
    rows = [
        {
            "engine": "PostgreSQL",
            "object": "native materialized view",
            "maintenance": f"manual refresh; blocking {pg['refreshes'][0]['refresh_ms']:.0f}ms, concurrent {pg['refreshes'][1]['refresh_ms']:.0f}ms",
            "readers": f"blocking refresh made one read wait {pg['refreshes'][0]['reader_max_ms']:.0f}ms; CONCURRENTLY max {pg['refreshes'][1]['reader_max_ms']:.1f}ms",
            "writers": f"batch ratio {pg['write_with_matview_ms'] / pg['write_without_matview_ms']:.2f}x; cost deferred to refresh",
            "freshness": "stale until refresh; no built-in last_refreshed_at",
        },
        {
            "engine": "SQL Server",
            "object": "indexed view",
            "maintenance": f"synchronous; initial clustered index measured {sqlserver['create_indexed_view_ms']:.0f}ms",
            "readers": "no refresh window; consistency maintained with base tables",
            "writers": f"batch ratio {sqlserver['write_ratio']:.2f}x in the lab",
            "freshness": "current after each committed write",
        },
        {
            "engine": "MySQL / MariaDB",
            "object": "summary table you own",
            "maintenance": f"rebuild+atomic swap measured {mysql['atomic_rebuild']['total_ms']:.0f}ms; rename step {mysql['atomic_rebuild']['rename_ms']:.0f}ms",
            "readers": f"{len(mysql['atomic_rebuild']['reader_errors'])} reader errors; max read {mysql['atomic_rebuild']['reader_max_ms']:.0f}ms",
            "writers": f"rebuild does not tax writes; optional triggers measured {mysql['trigger_write_ratio']:.2f}x",
            "freshness": "stale until rebuild unless triggers maintain it",
        },
    ]
    pg_ratio = pg["write_with_matview_ms"] / pg["write_without_matview_ms"]
    es_rows = [
        {
            "engine": "PostgreSQL",
            "object": "vista materializada nativa",
            "maintenance": f"refresh manual; bloqueante {pg['refreshes'][0]['refresh_ms']:.0f}ms, concurrente {pg['refreshes'][1]['refresh_ms']:.0f}ms",
            "readers": f"el refresh bloqueante hizo esperar una lectura {pg['refreshes'][0]['reader_max_ms']:.0f}ms; CONCURRENTLY máx. {pg['refreshes'][1]['reader_max_ms']:.1f}ms",
            "writers": f"ratio de batch {pg_ratio:.2f}x; costo diferido al refresh",
            "freshness": "desfasada hasta refresh; no hay last_refreshed_at incorporado",
        },
        {
            "engine": "SQL Server",
            "object": "vista indexada",
            "maintenance": f"sincrónico; índice clustered inicial medido en {sqlserver['create_indexed_view_ms']:.0f}ms",
            "readers": "sin ventana de refresh; consistencia mantenida con las tablas base",
            "writers": f"ratio de batch {sqlserver['write_ratio']:.2f}x en el laboratorio",
            "freshness": "actualizada tras cada escritura confirmada",
        },
        {
            "engine": "MySQL / MariaDB",
            "object": "summary table propia",
            "maintenance": f"rebuild+swap atómico medido en {mysql['atomic_rebuild']['total_ms']:.0f}ms; rename {mysql['atomic_rebuild']['rename_ms']:.0f}ms",
            "readers": f"{len(mysql['atomic_rebuild']['reader_errors'])} errores de lectura; lectura máx. {mysql['atomic_rebuild']['reader_max_ms']:.0f}ms",
            "writers": f"rebuild no castiga escrituras; triggers opcionales midieron {mysql['trigger_write_ratio']:.2f}x",
            "freshness": "desfasada hasta rebuild salvo triggers",
        },
    ]
    columns = ["object", "maintenance", "readers", "writers", "freshness"]
    labels = {
        "en": {
            "headings": ["Object", "Maintenance", "Readers", "Writers", "Freshness"],
            "engine": "Engine",
            "title": "Measured operational matrix for materialized report tables",
            "desc": "Matrix comparing PostgreSQL materialized views, SQL Server indexed views, and MySQL summary tables.",
            "mobile_desc": "Mobile card layout of the operational comparison.",
            "headline": "The operational difference is the deciding factor",
            "sub_desktop": "Measured in Docker on 2026-12-07 · same logical report, 500k orders / 1M items",
            "sub_mobile": "Measured in Docker · 500k orders / 1M items",
            "foot": "SQL Server edition note: the lab used Developer Edition; automatic indexed-view matching depends on edition/environment.",
        },
        "es": {
            "headings": ["Objeto", "Mantenimiento", "Lectores", "Escrituras", "Frescura"],
            "engine": "Motor",
            "title": "Matriz operativa medida para tablas de reportes materializados",
            "desc": "Matriz que compara vistas materializadas PostgreSQL, indexed views SQL Server y summary tables MySQL.",
            "mobile_desc": "Tarjetas móviles de la comparación operativa.",
            "headline": "La diferencia operativa es la parte decisiva",
            "sub_desktop": "Medido en Docker el 2026-12-07 · mismo reporte lógico, 500 mil orders / 1M items",
            "sub_mobile": "Medido en Docker · 500 mil orders / 1M items",
            "foot": "Nota de edición SQL Server: el laboratorio usó Developer Edition; el matching automático depende de edición/entorno.",
        },
    }

    def desktop(data_rows, locale):
        t = labels[locale]
        headings = t["headings"]
        width, height = 1320, 520
        parts = svg_header(width, height, t["title"], t["desc"])
        parts.append(txt(24, 38, t["headline"], 24, "#f8fafc", "700"))
        parts.append(txt(24, 63, t["sub_desktop"], 13, "#94a3b8"))
        x0, y0, label_w, col_w, row_h = 20, 92, 150, 220, 116
        parts.append(f'<rect x="{x0}" y="{y0}" width="{width-40}" height="44" rx="8" fill="#1e293b"/>')
        parts.append(txt(x0+14, y0+28, t["engine"], 12, "#93c5fd", "700"))
        for i, h in enumerate(headings):
            parts.append(txt(x0+label_w+i*col_w+12, y0+28, h, 12, "#93c5fd", "700"))
        y = y0 + 50
        for row in data_rows:
            parts.append(f'<rect x="{x0}" y="{y}" width="{width-40}" height="{row_h-8}" rx="8" fill="#111c2e"/>')
            parts.append(txt(x0+14, y+32, row["engine"], 15, "#f8fafc", "700"))
            for i, key in enumerate(columns):
                xx = x0+label_w+i*col_w+12
                lines = wrap(row[key], 32)[:4]
                for j, line in enumerate(lines):
                    parts.append(txt(xx, y+25+j*18, line, 11, "#cbd5e1"))
            y += row_h
        parts.append(txt(24, height-22, t["foot"], 11, "#94a3b8"))
        parts.append("</svg>")
        return "\n".join(parts)

    def mobile(data_rows, locale):
        t = labels[locale]
        headings = t["headings"]
        width, height = 640, 900
        parts = svg_header(width, height, t["title"], t["mobile_desc"])
        parts.append(txt(20, 34, t["headline"], 20, "#f8fafc", "700"))
        parts.append(txt(20, 58, t["sub_mobile"], 12, "#94a3b8"))
        y = 82
        for row in data_rows:
            parts.append(f'<rect x="18" y="{y}" width="{width-36}" height="255" rx="12" fill="#1e293b"/>')
            parts.append(txt(34, y+28, row["engine"], 17, "#f8fafc", "700"))
            yy = y + 55
            for key, label in zip(columns, headings):
                parts.append(txt(34, yy, label, 11, "#93c5fd", "700"))
                lines = wrap(row[key], 62)[:2]
                for line in lines:
                    yy += 16
                    parts.append(txt(34, yy, line, 11, "#cbd5e1"))
                yy += 23
            y += 270
        parts.append("</svg>")
        return "\n".join(parts)

    write(RESULTS / "dbviews-operational-matrix.svg", desktop(rows, "en"))
    write(RESULTS / "dbviews-operational-matrix-mobile.svg", mobile(rows, "en"))
    write(RESULTS / "dbviews-operational-matrix.es.svg", desktop(es_rows, "es"))
    write(RESULTS / "dbviews-operational-matrix-mobile.es.svg", mobile(es_rows, "es"))
    return rows


TRANSLATIONS = {
    "PostgreSQL refresh: reader impact": "PostgreSQL refresh: efecto en lectores",
    "500k orders · PostgreSQL 16.16 · measured 2026-12-07": "500 mil orders · PostgreSQL 16.16 · medido 2026-12-07",
    "Log scale. Blocking refresh stalled one reader; CONCURRENTLY stayed at baseline.": "Escala logarítmica. El refresh bloqueante frenó lecturas; CONCURRENTLY no lo hizo.",
    "Ratio = write time with maintained result / without it · measured 2026-12-07": "Ratio = escritura con resultado mantenido / sin él · medido 2026-12-07",
    "PostgreSQL compares before/after matview creation; MySQL measures optional triggers.": "PostgreSQL compara antes/después de la matview; MySQL mide triggers opcionales.",
    "PostgreSQL refresh blocking measured with a concurrent reader": "Bloqueo de refresh PostgreSQL medido con un lector concurrente",
    "Line chart comparing read latency while REFRESH MATERIALIZED VIEW runs with and without CONCURRENTLY.": "Gráfico de latencia de lectura mientras REFRESH MATERIALIZED VIEW corre con y sin CONCURRENTLY.",
    "Write cost of maintaining precomputed database results": "Costo de escritura de mantener resultados precomputados",
    "Bar chart comparing write time with and without the maintained result object in each measured database.": "Gráfico de barras del tiempo de escritura con y sin el objeto mantenido en cada base medida.",
    "What happens to readers during PostgreSQL refresh?": "¿Qué les pasa a los lectores durante el refresh de PostgreSQL?",
    "500k orders · 1M order items · PostgreSQL 16.16 container · measured 2026-12-07": "500 mil orders · 1M order items · contenedor PostgreSQL 16.16 · medido el 2026-12-07",
    "refresh": "refresh",
    "max read": "lectura máx.",
    "no reader errors": "sin errores de lectura",
    "Log scale. The blocking run had one read waiting almost the full refresh; CONCURRENTLY kept reads at baseline.": "Escala logarítmica. En la corrida bloqueante una lectura esperó casi todo el refresh; CONCURRENTLY mantuvo las lecturas en baseline.",
    "Who pays on the write path?": "¿Quién paga en el camino de escritura?",
    "Same batch shape · ratio = write time with maintained result / without it · measured 2026-12-07": "Misma forma de batch · ratio = tiempo de escritura con resultado mantenido / sin él · medido el 2026-12-07",
    "PostgreSQL materialized view": "Vista materializada PostgreSQL",
    "SQL Server indexed view": "Vista indexada SQL Server",
    "MySQL trigger summary": "Resumen MySQL con triggers",
    "maintenance deferred to refresh": "mantenimiento diferido al refresh",
    "maintained synchronously": "mantenida sincrónicamente",
    "optional near-real-time variant": "variante opcional casi en tiempo real",
    "PostgreSQL measured the same insert batch before/after creating the matview; MySQL measures triggers, not the safer rebuild+swap default.": "PostgreSQL midió el mismo batch de inserts antes/después de crear la matview; MySQL mide triggers, no el default más seguro rebuild+swap.",
    "The operational difference is the real feature": "La diferencia operativa es la verdadera feature",
    "Measured in Docker on 2026-12-07 · same logical report, 500k orders / 1M items": "Medido en Docker el 2026-12-07 · mismo reporte lógico, 500 mil orders / 1M items",
    "Measured in Docker · 500k orders / 1M items": "Medido en Docker · 500 mil orders / 1M items",
    "Engine": "Motor",
    "Object": "Objeto",
    "Maintenance": "Mantenimiento",
    "Readers": "Lectores",
    "Writers": "Escrituras",
    "Freshness": "Frescura",
    "native materialized view": "vista materializada nativa",
    "indexed view": "vista indexada",
    "summary table you own": "summary table que controlás",
    "manual refresh; blocking": "refresh manual; bloqueante",
    "stale until refresh; no built-in last_refreshed_at": "desfasada hasta refresh; no hay last_refreshed_at incorporado",
    "synchronous; initial clustered index measured": "sincrónicamente; índice clustered inicial medido en",
    "no refresh window; consistency maintained with base tables": "sin ventana de refresh; consistencia mantenida con las tablas base",
    "current after each committed write": "actualizada tras cada escritura confirmada",
    "stale until rebuild unless triggers maintain it": "desfasada hasta rebuild salvo triggers",
    "SQL Server edition note: the lab used Developer Edition; automatic indexed-view matching depends on edition/environment.": "Nota de edición SQL Server: el laboratorio usó Developer Edition; el matching automático depende de edición/entorno.",
}


def localize_decimal_text(text):
    def replace_in_text_node(match):
        content = re.sub(r"(?<=\d)\.(?=\d)", ",", match.group(1))
        return f">{content}<"

    localized = re.sub(r">([^<>]+)<", replace_in_text_node, text)
    return localized.replace("PostgreSQL 16,16", "PostgreSQL 16.16")


def translate_file(source, target):
    text = source.read_text(encoding="utf-8")
    for en, es in sorted(TRANSLATIONS.items(), key=lambda kv: len(kv[0]), reverse=True):
        text = text.replace(en, es)
    target.write_text(localize_decimal_text(text), encoding="utf-8")


def main():
    pg = load("postgres-results.json")
    mysql = load("mysql-results.json")
    sqlserver = load("sqlserver-results.json")
    build_refresh_timeline(pg)
    write_rows = build_write_chart(pg, mysql, sqlserver)
    matrix_rows = build_matrix(pg, mysql, sqlserver)

    dataset = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "dataset": {"orders": 500000, "order_items": 1000000},
        "versions": {
            "postgresql": pg["version"],
            "mysql": mysql["version"],
            "sqlserver": f"{sqlserver['version']} {sqlserver['edition']}",
        },
        "postgresql": {
            "regular_view_ms": pg["regular_view_ms"],
            "matview_read_ms": pg["matview_read_ms"],
            "create_matview_ms": pg["create_matview_ms"],
            "blocking_refresh_ms": pg["refreshes"][0]["refresh_ms"],
            "concurrent_refresh_ms": pg["refreshes"][1]["refresh_ms"],
            "blocking_max_read_ms": pg["refreshes"][0]["reader_max_ms"],
            "concurrent_max_read_ms": pg["refreshes"][1]["reader_max_ms"],
            "write_ratio": round(pg["write_with_matview_ms"] / pg["write_without_matview_ms"], 2),
            "sizes": pg["sizes"],
        },
        "mysql": {
            "regular_view_ms": mysql["regular_view_ms"],
            "summary_read_ms": mysql["summary_read_ms"],
            "create_summary_ms": mysql["create_summary_ms"],
            "atomic_rebuild_total_ms": mysql["atomic_rebuild"]["total_ms"],
            "atomic_rename_ms": mysql["atomic_rebuild"]["rename_ms"],
            "reader_errors": len(mysql["atomic_rebuild"]["reader_errors"]),
            "trigger_write_ratio": mysql["trigger_write_ratio"],
        },
        "sqlserver": {
            "regular_view_ms": sqlserver["regular_view_ms"],
            "indexed_view_noexpand_ms": sqlserver["indexed_view_noexpand_ms"],
            "create_indexed_view_ms": sqlserver["create_indexed_view_ms"],
            "write_ratio": sqlserver["write_ratio"],
            "count_big_error": sqlserver["errors"][0]["error"],
        },
        "matrix_rows": matrix_rows,
        "write_rows": write_rows,
    }
    write(RESULTS / "evidence-matrix.json", json.dumps(dataset, indent=2))

    md = ["| Engine | Object | Maintenance | Readers | Writers | Freshness |", "|---|---|---|---|---|---|"]
    for row in matrix_rows:
        md.append(f"| {row['engine']} | {row['object']} | {row['maintenance']} | {row['readers']} | {row['writers']} | {row['freshness']} |")
    write(RESULTS / "evidence-matrix.md", "\n".join(md) + "\n")

    for stem in ["dbviews-refresh-timeline", "dbviews-write-cost"]:
        translate_file(RESULTS / f"{stem}.svg", RESULTS / f"{stem}.es.svg")
        translate_file(RESULTS / f"{stem}-mobile.svg", RESULTS / f"{stem}-mobile.es.svg")
    for path in RESULTS.glob("dbviews-*.es.svg"):
        path.write_text(localize_decimal_text(path.read_text(encoding="utf-8")), encoding="utf-8")
    print("built evidence matrix and SVG visualizations")


if __name__ == "__main__":
    main()
