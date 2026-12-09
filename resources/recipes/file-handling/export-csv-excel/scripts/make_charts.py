"""Generate the evidence SVGs from measured results.

Inputs:  results/benchmark-results.json, results/http-results.json
Outputs: results/export-memory-scaling.svg (+ -mobile, .es variants)
         results/export-first-byte.svg (+ variants)
         results/export-memory-500k.svg (+ variants)

Hand-written SVG on purpose: no chart library in the loop, the design is
tailored to these numbers. Text is parameterized EN/ES so both language
variants come from the same data.
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"

FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"
MONO = "ui-monospace, 'Cascadia Code', Consolas, monospace"
INK = "#1c2530"
MUTED = "#5c6b7a"
GRID = "#dbe3ea"

COLORS = {
    "csv-stream": "#0e7a4f",
    "pandas-memory": "#b3451e",
    "openpyxl-memory": "#a01e64",
    "openpyxl-writeonly": "#1e62b3",
    "csv-buffered": "#7a6410",
}
FORMAT_COLORS = {"csv": "#0e7a4f", "xlsx": "#a01e64"}


def svg_open(w, h):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" '
            f'width="{w}" height="{h}" font-family="{FONT}">',
            f'<rect width="{w}" height="{h}" fill="#ffffff"/>']


def esc(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(parts, x, y, content, size=13, fill=INK, anchor="start", weight=None, mono=False):
    family = MONO if mono else FONT
    weight_attr = f' font-weight="{weight}"' if weight else ""
    parts.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" '
                 f'text-anchor="{anchor}" font-family="{family}"{weight_attr}>{esc(content)}</text>')


T = {
    "en": {
        "scaling_title": "Peak memory while exporting users from SQLite, measured",
        "scaling_sub": "Same 8-column rows, same machine. External RSS sampling of each subprocess, 15 ms interval.",
        "rows_label": "rows exported",
        "mem_label": "peak RSS, MB (log scale)",
        "flat_note": "streaming: flat at any size",
        "source": "Source: results/benchmark-results.json · measured {date} · stack-practices-resources",
        "bar_title": "Peak memory exporting 500,000 rows, measured per implementation",
        "bar_sub": "Peak RSS includes each runtime baseline (JVM ~150 MB, Node ~40 MB, Python ~15 MB). Shape matters more than absolutes.",
        "oom": "crashed: OutOfMemoryError with -Xmx6g",
        "ttfb_title": "When the first byte actually reaches the client",
        "ttfb_sub": "Same endpoint, same 20,000 rows. Bar length = total response time; the colored segment is time before the first byte.",
        "ttfb_csv": "CSV streaming",
        "ttfb_xlsx": "XLSX (SheetJS, then send)",
        "ttfb_first": "first byte at {ms} ms",
        "scale_title": "First-byte delay grows with export size",
        "scale_sub": "Time to first byte at growing row counts, same endpoints. CSV streaming stays flat; XLSX waits grow with generation time.",
        "scale_csv": "CSV streaming",
        "scale_xlsx": "XLSX (buffered)",
        "scale_rows": "rows",
        "ttfb_nothing": "nothing sent yet — the zip must close first",
        "ttfb_done": "done at {ms} ms",
        "legend_streaming": "generating + sending nothing",
        "legend_flowing": "bytes flowing to the client",
    },
    "es": {
        "scaling_title": "Memoria pico exportando usuarios desde SQLite, medida",
        "scaling_sub": "Mismas filas de 8 columnas, misma máquina. Muestreo RSS externo de cada subproceso, intervalo de 15 ms.",
        "rows_label": "filas exportadas",
        "mem_label": "RSS pico, MB (escala log)",
        "flat_note": "streaming: plano a cualquier tamaño",
        "source": "Fuente: results/benchmark-results.json · medido el {date} · stack-practices-resources",
        "bar_title": "Memoria pico exportando 500.000 filas, medida por implementación",
        "bar_sub": "El RSS pico incluye la base de cada runtime (JVM ~150 MB, Node ~40 MB, Python ~15 MB). Importa más la forma que el absoluto.",
        "oom": "falló: OutOfMemoryError con -Xmx6g",
        "ttfb_title": "Cuándo llega realmente el primer byte al cliente",
        "ttfb_sub": "Mismo endpoint, mismas 20.000 filas. Largo de barra = tiempo total; el segmento coloreado es el tiempo hasta el primer byte.",
        "ttfb_csv": "CSV en streaming",
        "ttfb_xlsx": "XLSX (SheetJS, luego enviar)",
        "ttfb_first": "primer byte a los {ms} ms",
        "scale_title": "La espera del primer byte crece con el tamaño",
        "scale_sub": "Tiempo hasta el primer byte con filas crecientes, mismos endpoints. El CSV en streaming se mantiene plano; la espera del XLSX crece con la generación.",
        "scale_csv": "CSV en streaming",
        "scale_xlsx": "XLSX (buffered)",
        "scale_rows": "filas",
        "ttfb_nothing": "aún no se envía nada — el zip tiene que cerrarse antes",
        "ttfb_done": "termina a los {ms} ms",
        "legend_streaming": "generando + sin enviar nada",
        "legend_flowing": "bytes fluyendo al cliente",
    },
}


def fmt_mb(v):
    if v >= 1000:
        return f"{v/1000:.1f} GB"
    return f"{v:.0f} MB"


def load():
    bench = json.loads((RESULTS / "benchmark-results.json").read_text(encoding="utf-8"))
    http = json.loads((RESULTS / "http-results.json").read_text(encoding="utf-8"))
    return bench, http


def scaling_chart(lang: str, mobile: bool) -> str:
    t = T[lang]
    bench, _ = load()
    date = bench["measured_at"][:10]
    series = {}
    for run in bench["runs"]:
        if run["label"].startswith("python/") and run["returncode"] == 0:
            mode = run["label"].split("/")[1]
            if mode in COLORS and mode != "csv-buffered":
                series.setdefault(mode, []).append((run["rows"], run["peak_rss_bytes"] / 1e6))
    for mode in series:
        series[mode].sort()

    w, h = (640, 560) if mobile else (1180, 620)
    ml, mr, mt, mb = (78, 18, 92, 96) if mobile else (90, 30, 96, 84)
    pw, ph = w - ml - mr, h - mt - mb
    parts = svg_open(w, h)
    text(parts, ml - 10 if mobile else ml, 34, t["scaling_title"], size=19 if mobile else 22, weight="600")
    text(parts, ml - 10 if mobile else ml, 60, t["scaling_sub"], size=11.5 if mobile else 13, fill=MUTED)

    xs = sorted({r for s in series.values() for r, _ in s})
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = 20, 2000

    def xmap(rows):
        return ml + (rows - xmin) / (xmax - xmin) * pw

    def ymap(mb):
        return mt + ph - (math.log10(mb) - math.log10(ymin)) / (math.log10(ymax) - math.log10(ymin)) * ph

    for tick, label in [(25, "25"), (50, "50"), (100, "100"), (250, "250"), (500, "500"), (1000, "1000"), (2000, "2000")]:
        y = ymap(tick)
        parts.append(f'<line x1="{ml}" y1="{y}" x2="{w - mr}" y2="{y}" stroke="{GRID}" stroke-width="1"/>')
        text(parts, ml - 8, y + 4, label, size=11, fill=MUTED, anchor="end")
    for rows in xs:
        x = xmap(rows)
        parts.append(f'<line x1="{x}" y1="{mt}" x2="{x}" y2="{mt + ph}" stroke="{GRID}" stroke-width="0.5"/>')
        text(parts, x, mt + ph + 20, f"{rows // 1000}K", size=11.5, fill=MUTED, anchor="middle")
    text(parts, ml + pw / 2, mt + ph + (56 if mobile else 44), t["rows_label"], size=12.5, fill=MUTED, anchor="middle")
    text(parts, 16 if mobile else 22, mt - 8, t["mem_label"], size=12.5, fill=MUTED)

    legend_x = ml + (10 if mobile else 24)
    legend_y = mt + (6 if mobile else 8)
    labels = {
        "csv-stream": "csv.writer streaming",
        "csv-buffered": "csv.writer after loading all rows",
        "pandas-memory": "pandas.to_csv (whole DataFrame)",
        "openpyxl-memory": "openpyxl normal workbook",
        "openpyxl-writeonly": "openpyxl write_only",
    } if lang == "en" else {
        "csv-stream": "csv.writer en streaming",
        "csv-buffered": "csv.writer tras cargar todo",
        "pandas-memory": "pandas.to_csv (DataFrame completo)",
        "openpyxl-memory": "openpyxl workbook normal",
        "openpyxl-writeonly": "openpyxl write_only",
    }
    order = ["openpyxl-memory", "pandas-memory", "openpyxl-writeonly", "csv-stream"]
    for i, mode in enumerate(order):
        if mode not in series:
            continue
        y = legend_y + i * (20 if mobile else 22)
        parts.append(f'<rect x="{legend_x}" y="{y - 9}" width="14" height="4" fill="{COLORS[mode]}"/>')
        text(parts, legend_x + 20, y - 4, labels[mode], size=11 if mobile else 12)

    for mode, points in series.items():
        color = COLORS[mode]
        path = " ".join(f"{'M' if i == 0 else 'L'}{xmap(r):.1f},{ymap(mb):.1f}" for i, (r, mb) in enumerate(points))
        parts.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.5"/>')
        for r, mb in points:
            parts.append(f'<circle cx="{xmap(r):.1f}" cy="{ymap(mb):.1f}" r="3.5" fill="{color}"/>')
        last_r, last_mb = points[-1]
        text(parts, xmap(last_r) - 6, ymap(last_mb) - 10, fmt_mb(last_mb), size=11.5, fill=color, anchor="end", weight="600")

    if "csv-stream" in series:
        y = ymap(series["csv-stream"][-1][1])
        text(parts, ml + pw - 8, y + 22, t["flat_note"], size=11.5, fill=COLORS["csv-stream"], anchor="end")

    text(parts, ml, h - 12, t["source"].format(date=date), size=10.5, fill=MUTED)
    parts.append("</svg>")
    return "\n".join(parts)


def bars_500k(lang: str, mobile: bool) -> str:
    t = T[lang]
    bench, _ = load()
    date = bench["measured_at"][:10]
    rows_500k = [r for r in bench["runs"] if r["rows"] == 500000]
    order_keys = ["python/csv-stream", "python/csv-buffered", "python/pandas-memory",
                  "python/openpyxl-memory", "python/openpyxl-writeonly",
                  "node/fastcsv-stream", "node/xlsx-memory",
                  "java/csv-stream", "java/sxssf-stream", "java/xssf-memory"]
    runs = {r["label"]: r for r in rows_500k}
    entries = [(k, runs[k]) for k in order_keys if k in runs]

    row_h = 34 if mobile else 40
    w = 640 if mobile else 1180
    ml = 210 if mobile else 260
    mr = 110 if mobile else 130
    mt = 110 if mobile else 100
    pw = w - ml - mr
    h = mt + row_h * len(entries) + 60
    parts = svg_open(w, h)
    text(parts, 24, 36, t["bar_title"], size=18 if mobile else 22, weight="600")
    if mobile:
        text(parts, 24, 58, t["bar_sub"][:105], size=11, fill=MUTED)
        text(parts, 24, 74, t["bar_sub"][105:], size=11, fill=MUTED)
    else:
        text(parts, 24, 62, t["bar_sub"], size=13, fill=MUTED)

    xmax = 2600

    def xmap(mb):
        return ml + mb / xmax * pw

    for tick in [0, 500, 1000, 1500, 2000, 2500]:
        x = xmap(tick)
        parts.append(f'<line x1="{x}" y1="{mt - 6}" x2="{x}" y2="{mt + row_h * len(entries)}" stroke="{GRID}"/>')
        label = f"{tick / 1000:.1f} GB" if tick >= 1000 else (f"{tick} MB" if tick else "0")
        text(parts, x, mt + row_h * len(entries) + 20, label, size=11, fill=MUTED, anchor="middle")

    for i, (label, run) in enumerate(entries):
        y = mt + i * row_h
        mid = y + row_h / 2
        text(parts, ml - 10, mid + 4, label, size=11.5 if mobile else 12.5, anchor="end", mono=True)
        fmt = run.get("format", "csv")
        color = FORMAT_COLORS[fmt]
        if run["returncode"] != 0:
            parts.append(f'<rect x="{ml}" y="{y + 6}" width="{pw}" height="{row_h - 14}" fill="#f1e2e2" stroke="#c99" stroke-dasharray="4 3"/>')
            text(parts, ml + 8, mid + 4, t["oom"], size=11.5, fill="#8a3030")
            continue
        mb = run["peak_rss_bytes"] / 1e6
        bw = max(xmap(mb) - ml, 2)
        parts.append(f'<rect x="{ml}" y="{y + 6}" width="{bw:.1f}" height="{row_h - 14}" fill="{color}" opacity="0.85"/>')
        text(parts, ml + bw + 8, mid + 4, fmt_mb(mb), size=11.5, weight="600", fill=color)

    text(parts, ml, h - 10, t["source"].format(date=date), size=10.5, fill=MUTED)
    parts.append("</svg>")
    return "\n".join(parts)


def first_byte(lang: str, mobile: bool) -> str:
    t = T[lang]
    _, http = load()
    date = http["measured_at"][:10]
    csvd = http["tests"]["ttfb"]["csv_streaming"]
    xlsxd = http["tests"]["ttfb"]["xlsx_buffered"]

    w = 640 if mobile else 1180
    h = 360 if mobile else 330
    ml, mr, mt = 24, 24, 118 if mobile else 104
    pw = w - ml - mr
    max_ms = max(csvd["total_seconds"], xlsxd["total_seconds"]) * 1000 * 1.1

    def xmap(ms):
        return ml + ms / max_ms * pw

    parts = svg_open(w, h)
    text(parts, ml, 36, t["ttfb_title"], size=18 if mobile else 22, weight="600")
    if mobile:
        sub = t["ttfb_sub"]
        text(parts, ml, 60, sub[:95], size=11, fill=MUTED)
        text(parts, ml, 76, sub[95:], size=11, fill=MUTED)
    else:
        text(parts, ml, 62, t["ttfb_sub"], size=13, fill=MUTED)

    rows = [
        (t["ttfb_csv"], csvd, "#0e7a4f"),
        (t["ttfb_xlsx"], xlsxd, "#a01e64"),
    ]
    bar_h = 42
    gap = 74 if mobile else 66
    for i, (label, data, color) in enumerate(rows):
        y = mt + i * (bar_h + gap)
        total_ms = data["total_seconds"] * 1000
        ttfb_ms = data["ttfb_seconds"] * 1000
        text(parts, ml, y - 10, label, size=13, weight="600")
        # waiting segment: nothing reaches the client yet
        wait_w = max(xmap(ttfb_ms) - ml, 1.5)
        parts.append(f'<rect x="{ml}" y="{y}" width="{wait_w:.1f}" height="{bar_h}" fill="{color}"/>')
        # flowing segment
        flow_x = xmap(ttfb_ms)
        flow_w = max(xmap(total_ms) - flow_x, 1.5)
        parts.append(f'<rect x="{flow_x:.1f}" y="{y}" width="{flow_w:.1f}" height="{bar_h}" fill="{color}" opacity="0.28"/>')
        parts.append(f'<line x1="{flow_x:.1f}" y1="{y - 4}" x2="{flow_x:.1f}" y2="{y + bar_h + 4}" stroke="{color}" stroke-width="2.5"/>')
        text(parts, flow_x + (8 if i == 0 else -8), y + bar_h + 22,
             t["ttfb_first"].format(ms=round(ttfb_ms)), size=12, fill=color, anchor="start" if i == 0 else "end", weight="600")
        text(parts, xmap(total_ms) + 8, y + bar_h / 2 + 4, t["ttfb_done"].format(ms=round(total_ms)), size=11.5, fill=MUTED)
    if xlsxd["ttfb_seconds"] > 0:
        y2 = mt + bar_h + gap
        wait_w = xmap(xlsxd["ttfb_seconds"] * 1000) - ml
        if wait_w > (150 if mobile else 260):
            text(parts, ml + wait_w / 2, y2 + bar_h / 2 + 4, t["ttfb_nothing"], size=11,
                 fill="#ffffff", anchor="middle")

    leg_y = h - 44
    parts.append(f'<rect x="{ml}" y="{leg_y - 10}" width="14" height="10" fill="{INK}"/>')
    text(parts, ml + 20, leg_y, t["legend_streaming"], size=11.5, fill=MUTED)
    x2 = ml + (250 if mobile else 300)
    parts.append(f'<rect x="{x2}" y="{leg_y - 10}" width="14" height="10" fill="{INK}" opacity="0.28"/>')
    text(parts, x2 + 20, leg_y, t["legend_flowing"], size=11.5, fill=MUTED)
    text(parts, ml, h - 10, t["source"].format(date=date).replace("benchmark-results", "http-results"), size=10.5, fill=MUTED)
    parts.append("</svg>")
    return "\n".join(parts)


def ttfb_scaling(lang: str, mobile: bool) -> str:
    t = T[lang]
    data = json.loads((RESULTS / "ttfb-scaling.json").read_text(encoding="utf-8"))
    date = data["measured_at"][:10]
    runs = data["runs"]

    w = 640 if mobile else 1180
    h = 430 if mobile else 400
    ml = 70 if mobile else 90
    mr, mt, mb = 30, 118 if mobile else 100, 60
    pw = w - ml - mr
    ph = h - mt - mb
    max_ms = max(r["xlsx_buffered"]["median_ttfb_seconds"] for r in runs) * 1000 * 1.15
    n = len(runs)

    def xmap(i):
        return ml + (i + 0.5) / n * pw

    def ymap(ms):
        return mt + ph - ms / max_ms * ph

    parts = svg_open(w, h)
    text(parts, 24, 36, t["scale_title"], size=18 if mobile else 22, weight="600")
    sub = t["scale_sub"]
    if mobile:
        text(parts, 24, 60, sub[:92], size=11, fill=MUTED)
        text(parts, 24, 76, sub[92:184], size=11, fill=MUTED)
        text(parts, 24, 92, sub[184:], size=11, fill=MUTED)
    else:
        text(parts, 24, 62, sub, size=13, fill=MUTED)

    for frac in [0, 0.25, 0.5, 0.75, 1.0]:
        ms = max_ms / 1.15 * frac
        y = ymap(ms)
        parts.append(f'<line x1="{ml}" y1="{y:.1f}" x2="{w - mr}" y2="{y:.1f}" stroke="{GRID}"/>')
        label = f"{ms/1000:.1f} s" if ms >= 1000 else f"{round(ms)} ms"
        text(parts, ml - 8, y + 4, label, size=10.5, fill=MUTED, anchor="end")

    group_w = pw / n
    bar_w = min(group_w * 0.28, 34 if mobile else 46)
    for i, r in enumerate(runs):
        cx = xmap(i)
        csv_ms = r["csv_streaming"]["median_ttfb_seconds"] * 1000
        xlsx_ms = r["xlsx_buffered"]["median_ttfb_seconds"] * 1000
        for k, (ms, color) in enumerate([(csv_ms, "#0e7a4f"), (xlsx_ms, "#a01e64")]):
            x = cx + (k - 0.5) * (bar_w + 4) - bar_w / 2
            bh = max(mt + ph - ymap(ms), 2)
            parts.append(f'<rect x="{x:.1f}" y="{ymap(ms):.1f}" width="{bar_w}" height="{bh:.1f}" fill="{color}" opacity="0.88"/>')
        rows_label = "%dK" % (r["rows"] // 1000) if r["rows"] >= 1000 else str(r["rows"])
        text(parts, cx, mt + ph + 18, rows_label, size=11, fill=MUTED, anchor="middle")
        if not mobile or i % 2 == 0:
            text(parts, cx + (bar_w + 4) / 2, ymap(xlsx_ms) - 6, f"{xlsx_ms/1000:.1f} s" if xlsx_ms >= 1000 else f"{round(xlsx_ms)} ms",
                 size=10.5, fill="#a01e64", anchor="middle", weight="600")

    text(parts, ml + pw / 2, h - 34, t["scale_rows"], size=11, fill=MUTED, anchor="middle")
    leg_y = h - 12
    parts.append(f'<rect x="{ml}" y="{leg_y - 10}" width="14" height="10" fill="#0e7a4f"/>')
    text(parts, ml + 20, leg_y, t["scale_csv"], size=11.5, fill=MUTED)
    parts.append(f'<rect x="{ml + 150}" y="{leg_y - 10}" width="14" height="10" fill="#a01e64"/>')
    text(parts, ml + 170, leg_y, t["scale_xlsx"], size=11.5, fill=MUTED)
    parts.append("</svg>")
    return chr(10).join(parts)


def main():
    for lang in ["en", "es"]:
        suffix = "" if lang == "en" else ".es"
        for mobile in [False, True]:
            m = "-mobile" if mobile else ""
            (RESULTS / f"export-memory-scaling{m}{suffix}.svg").write_text(scaling_chart(lang, mobile), encoding="utf-8")
            (RESULTS / f"export-memory-500k{m}{suffix}.svg").write_text(bars_500k(lang, mobile), encoding="utf-8")
            (RESULTS / f"export-first-byte{m}{suffix}.svg").write_text(first_byte(lang, mobile), encoding="utf-8")
            (RESULTS / f"export-ttfb-scaling{m}{suffix}.svg").write_text(ttfb_scaling(lang, mobile), encoding="utf-8")
    print("wrote 12 svg variants to results/")


if __name__ == "__main__":
    main()
