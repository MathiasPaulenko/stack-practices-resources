from __future__ import annotations

import csv
import json
import math
import textwrap
from html import escape
from pathlib import Path
from typing import Any

from lab_common import OUTPUT_DIR

CHART_DIR = OUTPUT_DIR / "charts"
TODAY = "2026-12-09"

COLORS = {
    "ink": "#172033",
    "muted": "#5f6b7a",
    "grid": "#dbe2ea",
    "blue": "#2563eb",
    "cyan": "#0891b2",
    "orange": "#ea580c",
    "red": "#dc2626",
    "green": "#059669",
    "purple": "#7c3aed",
    "gray": "#94a3b8",
    "panel": "#f8fafc",
}

MECHANISM_LABELS = {
    "en": {
        "unlimited-no-reject": "no limit — probe",
        "unlimited": "no limit — fragile",
        "semaphore": "Semaphore(10)",
        "connector-limit": "TCPConnector(limit=10)",
        "rate-limiter": "strict limiter, target 20/s",
        "semaphore+rate-limiter": "Semaphore + strict limiter",
        "bounded-queue": "bounded queue, 10 workers",
    },
    "es": {
        "unlimited-no-reject": "sin límite — sonda",
        "unlimited": "sin límite — frágil",
        "semaphore": "Semaphore(10)",
        "connector-limit": "TCPConnector(limit=10)",
        "rate-limiter": "limiter estricto, objetivo 20/s",
        "semaphore+rate-limiter": "Semaphore + limiter estricto",
        "bounded-queue": "cola acotada, 10 workers",
    },
}

TEXT = {
    "en": {
        "source": "Source: local aiohttp harness, median of 3 runs, generated {date}. Microbenchmark, not a production guarantee.",
        "control_title": "Six measured fan-out controls",
        "control_subtitle": "60 requests against a 100 ms local endpoint. The fragile server returns 429 above 10 in-flight requests.",
        "inflight": "maximum observed in-flight",
        "rejected": "429 responses",
        "latency_title": "The same semaphore changes rate when latency changes",
        "latency_subtitle": "Measured start rate for 60 requests. The limiter target was 20 starts/second; Windows timer scheduling pulled the observed value below the target.",
        "memory_title": "A semaphore does not bound task creation",
        "memory_subtitle": "3,000 logical items. Peak Python allocations measured with tracemalloc; this excludes interpreter and OS memory.",
        "slow_title": "Per-host isolation protects the fast lane, at a cost",
        "slow_subtitle": "20 slow requests are queued before 20 fast requests. Slow host latency: 300 ms; fast host: 50 ms.",
        "fast_finish": "fast lane finished",
        "slow_finish": "slow lane finished",
        "seconds": "seconds",
        "tasks": "tasks created",
        "peak": "peak traced MiB",
        "gather": "gather: task per item",
        "queue": "bounded queue: 10 workers",
        "target": "target 20/s",
    },
    "es": {
        "source": "Fuente: harness local aiohttp, mediana de 3 ejecuciones, generado el {date}. Microbenchmark, no una garantía de producción.",
        "control_title": "Seis controles de fan-out medidos",
        "control_subtitle": "60 requests contra un endpoint local de 100 ms. El servidor frágil devuelve 429 por encima de 10 requests en vuelo.",
        "inflight": "máximo observado en vuelo",
        "rejected": "respuestas 429",
        "latency_title": "El mismo semáforo cambia de tasa cuando cambia la latencia",
        "latency_subtitle": "Tasa de inicio medida para 60 requests. El objetivo del limiter era 20 inicios/segundo; la temporización de Windows dejó el valor observado por debajo.",
        "memory_title": "Un semáforo no acota la creación de tasks",
        "memory_subtitle": "3.000 unidades lógicas. Pico de memoria Python medido con tracemalloc; excluye memoria del intérprete y del sistema operativo.",
        "slow_title": "El aislamiento por host protege el carril rápido, con un coste",
        "slow_subtitle": "20 requests lentas se encolan antes que 20 rápidas. Host lento: 300 ms; host rápido: 50 ms.",
        "fast_finish": "carril rápido terminado",
        "slow_finish": "carril lento terminado",
        "seconds": "segundos",
        "tasks": "tasks creadas",
        "peak": "pico medido en MiB",
        "gather": "gather: una task por item",
        "queue": "cola acotada: 10 workers",
        "target": "objetivo 20/s",
    },
}


def load_json(name: str) -> Any:
    return json.loads((OUTPUT_DIR / name).read_text(encoding="utf-8"))


def text(x: float, y: float, value: str, size: int = 14, color: str = COLORS["ink"], weight: int = 400, anchor: str = "start") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" '
        f'font-weight="{weight}" text-anchor="{anchor}" font-family="Inter, Segoe UI, Arial, sans-serif">{escape(value)}</text>'
    )


def rect(x: float, y: float, width: float, height: float, fill: str, rx: float = 0, opacity: float = 1.0) -> str:
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(width, 0):.1f}" height="{height:.1f}" fill="{fill}" rx="{rx}" opacity="{opacity}" />'


def line(x1: float, y1: float, x2: float, y2: float, color: str = COLORS["grid"], width: float = 1, dash: str | None = None) -> str:
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}"{dash_attr} />'


def svg_document(width: int, height: int, body: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">\n'
        f'<rect width="100%" height="100%" fill="white"/>\n'
        + "\n".join(body)
        + "\n</svg>\n"
    )


def add_header(parts: list[str], title: str, subtitle: str, width: int) -> float:
    mobile = width < 700
    title_size = 22 if mobile else 28
    subtitle_size = 11 if mobile else 14
    title_chars = max(24, int((width - 80) / (title_size * 0.54)))
    subtitle_chars = max(42, int((width - 80) / (subtitle_size * 0.55)))
    y = 40 if mobile else 46
    for line_text in textwrap.wrap(title, width=title_chars):
        parts.append(text(40, y, line_text, title_size, weight=700))
        y += title_size + 7
    y += 2
    for line_text in textwrap.wrap(subtitle, width=subtitle_chars):
        parts.append(text(40, y, line_text, subtitle_size, color=COLORS["muted"]))
        y += subtitle_size + 7
    return y - 7


def add_source(parts: list[str], lang: str, width: int, height: int) -> None:
    parts.append(text(40, height - 22, TEXT[lang]["source"].format(date=TODAY), 11, color=COLORS["muted"]))


def write_chart(name: str, lang: str, mobile: bool, content: str) -> None:
    suffix = "-mobile" if mobile else ""
    lang_suffix = ".es" if lang == "es" else ""
    path = CHART_DIR / f"{name}{suffix}{lang_suffix}.svg"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def control_chart(lang: str, mobile: bool) -> str:
    rows = load_json("control-summary.json")
    width, height = (640, 850) if mobile else (1200, 650)
    parts: list[str] = []
    header_bottom = add_header(parts, TEXT[lang]["control_title"], TEXT[lang]["control_subtitle"], width)
    left_label = 30 if mobile else 40
    label_width = 205 if mobile else 280
    panel_gap = 30 if mobile else 45
    panel_width = (width - left_label - label_width - panel_gap - 45) / 2 if not mobile else width - left_label - label_width - 30
    top = int(header_bottom + 38)
    row_h = 58 if mobile else 58
    x_bar = left_label + label_width
    x_429 = x_bar if mobile else x_bar + panel_width + panel_gap
    inflight_scale_max = 60
    reject_scale_max = 50

    if mobile:
        parts.append(text(x_bar, top - 12, TEXT[lang]["inflight"], 13, weight=700))
    else:
        parts.append(text(x_bar, top - 12, TEXT[lang]["inflight"], 13, weight=700))
        parts.append(text(x_429, top - 12, TEXT[lang]["rejected"], 13, weight=700))

    for index, row in enumerate(rows):
        y = top + index * row_h
        mechanism = row["mechanism"]
        label = MECHANISM_LABELS[lang][mechanism]
        parts.append(text(left_label, y + 20, label, 13, weight=600))
        detail = f"{row['duration_median_s']:.2f}s · {row['completion_throughput_median_rps']:.0f}/s · {row['tasks_created']} tasks"
        parts.append(text(left_label, y + 39, detail, 11, color=COLORS["muted"]))
        max_inflight = float(row["server_max_in_flight_median"])
        rejected = float(row["status_429_median"])
        bar_color = COLORS["red"] if mechanism.startswith("unlimited") else COLORS["blue"]
        parts.append(rect(x_bar, y + 7, panel_width, 18, COLORS["panel"], rx=4))
        parts.append(rect(x_bar, y + 7, panel_width * max_inflight / inflight_scale_max, 18, bar_color, rx=4))
        parts.append(text(x_bar + panel_width * max_inflight / inflight_scale_max + 7, y + 21, f"{max_inflight:.0f}", 12, weight=700))
        if mobile:
            parts.append(rect(x_bar, y + 33, panel_width, 10, COLORS["panel"], rx=3))
            parts.append(rect(x_bar, y + 33, panel_width * rejected / reject_scale_max, 10, COLORS["orange"], rx=3))
            parts.append(text(x_bar + panel_width - 2, y + 31, f"429 ×{rejected:.0f}", 10, color=COLORS["muted"], anchor="end"))
        else:
            parts.append(rect(x_429, y + 7, panel_width, 18, COLORS["panel"], rx=4))
            parts.append(rect(x_429, y + 7, panel_width * rejected / reject_scale_max, 18, COLORS["orange"], rx=4))
            parts.append(text(x_429 + panel_width * rejected / reject_scale_max + 7, y + 21, f"{rejected:.0f}", 12, weight=700))

    axis_y = top + len(rows) * row_h - 4
    for value in (0, 10, 30, 60):
        x = x_bar + panel_width * value / inflight_scale_max
        parts.append(line(x, top - 2, x, axis_y, COLORS["grid"]))
        parts.append(text(x, axis_y + 20, str(value), 10, color=COLORS["muted"], anchor="middle"))
    target_x = x_bar + panel_width * 10 / inflight_scale_max
    parts.append(line(target_x, top - 2, target_x, axis_y, COLORS["green"], 2, "5 4"))
    if not mobile:
        for value in (0, 25, 50):
            x = x_429 + panel_width * value / reject_scale_max
            parts.append(line(x, top - 2, x, axis_y, COLORS["grid"]))
            parts.append(text(x, axis_y + 20, str(value), 10, color=COLORS["muted"], anchor="middle"))
    else:
        parts.append(text(x_bar, top - 30, TEXT[lang]["inflight"] + " / 429", 12, weight=700))
    add_source(parts, lang, width, height)
    return svg_document(width, height, parts)


def latency_chart(lang: str, mobile: bool) -> str:
    rows = load_json("latency-summary.json")
    width, height = (640, 720) if mobile else (1120, 590)
    parts: list[str] = []
    header_bottom = add_header(parts, TEXT[lang]["latency_title"], TEXT[lang]["latency_subtitle"], width)
    chart_x = 95 if mobile else 120
    chart_y = int(max(120, header_bottom + 46))
    chart_w = width - chart_x - 55
    chart_h = height - chart_y - 150
    max_rate = 200
    latencies = [50, 200]
    group_w = chart_w / len(latencies)
    bar_gap = 18
    bar_w = min(86, (group_w - 90) / 2)

    for value in (0, 20, 50, 100, 150, 200):
        y = chart_y + chart_h - chart_h * value / max_rate
        parts.append(line(chart_x, y, chart_x + chart_w, y, COLORS["grid"]))
        parts.append(text(chart_x - 10, y + 4, str(value), 11, color=COLORS["muted"], anchor="end"))
    target_y = chart_y + chart_h - chart_h * 20 / max_rate
    parts.append(line(chart_x, target_y, chart_x + chart_w, target_y, COLORS["green"], 2, "6 4"))
    parts.append(text(chart_x + chart_w - 4, target_y - 7, TEXT[lang]["target"], 11, color=COLORS["green"], anchor="end"))

    for group_index, latency in enumerate(latencies):
        center = chart_x + group_w * group_index + group_w / 2
        for idx, mechanism in enumerate(("semaphore", "rate-limiter")):
            row = next(item for item in rows if item["mechanism"] == mechanism and item["latency_ms"] == latency)
            value = float(row["start_rate_median_rps"])
            x = center - bar_w - bar_gap / 2 if idx == 0 else center + bar_gap / 2
            bar_h = chart_h * value / max_rate
            color = COLORS["blue"] if mechanism == "semaphore" else COLORS["purple"]
            parts.append(rect(x, chart_y + chart_h - bar_h, bar_w, bar_h, color, rx=5))
            parts.append(text(x + bar_w / 2, chart_y + chart_h - bar_h - 8, f"{value + 1e-9:.1f}/s", 12, weight=700, anchor="middle"))
        parts.append(text(center, chart_y + chart_h + 30, f"{latency} ms latency" if lang == "en" else f"latencia {latency} ms", 13, weight=700, anchor="middle"))

    legend_y = height - 72
    parts.append(rect(40, legend_y - 12, 14, 14, COLORS["blue"], rx=3))
    parts.append(text(62, legend_y, "Semaphore(10)", 12))
    parts.append(rect(190, legend_y - 12, 14, 14, COLORS["purple"], rx=3))
    parts.append(text(212, legend_y, "AsyncLimiter strict", 12))
    add_source(parts, lang, width, height)
    return svg_document(width, height, parts)


def memory_chart(lang: str, mobile: bool) -> str:
    rows = load_json("memory-summary.json")
    width, height = (640, 560) if mobile else (1120, 520)
    parts: list[str] = []
    header_bottom = add_header(parts, TEXT[lang]["memory_title"], TEXT[lang]["memory_subtitle"], width)
    chart_x = 270 if not mobile else 235
    chart_y = int(max(140, header_bottom + 50))
    chart_w = width - chart_x - 105
    row_h = 105 if not mobile else 118
    min_log = math.log10(0.01)
    max_log = math.log10(10)

    def scale(value: float) -> float:
        return chart_w * (math.log10(max(value, 0.01)) - min_log) / (max_log - min_log)

    for tick in (0.01, 0.1, 1, 10):
        x = chart_x + scale(tick)
        parts.append(line(x, chart_y - 20, x, chart_y + row_h * 2 - 34, COLORS["grid"]))
        parts.append(text(x, chart_y + row_h * 2 - 8, f"{tick:g}", 10, color=COLORS["muted"], anchor="middle"))

    labels = {
        "gather-task-per-item": TEXT[lang]["gather"],
        "bounded-queue-worker-pool": TEXT[lang]["queue"],
    }
    colors = {
        "gather-task-per-item": COLORS["orange"],
        "bounded-queue-worker-pool": COLORS["green"],
    }
    for idx, row in enumerate(rows):
        shape = row["shape"]
        value = float(row["peak_traced_mib_median"])
        y = chart_y + idx * row_h
        parts.append(text(40, y + 20, labels[shape], 14, weight=700))
        parts.append(text(40, y + 42, f"{row['tasks_created']:.0f} {TEXT[lang]['tasks']}", 12, color=COLORS["muted"]))
        parts.append(rect(chart_x, y, chart_w, 34, COLORS["panel"], rx=5))
        parts.append(rect(chart_x, y, max(scale(value), 4), 34, colors[shape], rx=5))
        parts.append(text(chart_x + max(scale(value), 4) + 10, y + 23, f"{value:.2f} MiB", 13, weight=700))
    parts.append(text(chart_x, chart_y + row_h * 2 + 24, TEXT[lang]["peak"] + " (log scale)" if lang == "en" else TEXT[lang]["peak"] + " (escala log)", 11, color=COLORS["muted"]))
    add_source(parts, lang, width, height)
    return svg_document(width, height, parts)


def slow_host_chart(lang: str, mobile: bool) -> str:
    rows = load_json("per-host-summary.json")
    width, height = (640, 690) if mobile else (1120, 590)
    parts: list[str] = []
    header_bottom = add_header(parts, TEXT[lang]["slow_title"], TEXT[lang]["slow_subtitle"], width)
    chart_x = 105 if mobile else 130
    chart_y = int(max(120, header_bottom + 46))
    chart_w = width - chart_x - 60
    chart_h = height - chart_y - 150
    max_seconds = 1.4
    group_w = chart_w / len(rows)
    bar_gap = 14
    bar_w = min(80, (group_w - 80) / 2)

    for value in (0, 0.25, 0.5, 0.75, 1.0, 1.25):
        y = chart_y + chart_h - chart_h * value / max_seconds
        parts.append(line(chart_x, y, chart_x + chart_w, y, COLORS["grid"]))
        parts.append(text(chart_x - 10, y + 4, f"{value:g}", 11, color=COLORS["muted"], anchor="end"))

    labels = {
        "shared-semaphore": "shared Semaphore(10)" if lang == "en" else "Semaphore(10) compartido",
        "per-host-semaphores": "per-host semaphores" if lang == "en" else "semáforos por host",
        "connector-per-host": "limit_per_host=5",
    }
    for group_index, row in enumerate(rows):
        center = chart_x + group_w * group_index + group_w / 2
        values = [float(row["fast_finish_median_s"]), float(row["slow_finish_median_s"])]
        for idx, value in enumerate(values):
            x = center - bar_w - bar_gap / 2 if idx == 0 else center + bar_gap / 2
            bar_h = chart_h * value / max_seconds
            color = COLORS["cyan"] if idx == 0 else COLORS["purple"]
            parts.append(rect(x, chart_y + chart_h - bar_h, bar_w, bar_h, color, rx=5))
            parts.append(text(x + bar_w / 2, chart_y + chart_h - bar_h - 8, f"{value:.2f}s", 12, weight=700, anchor="middle"))
        parts.append(text(center, chart_y + chart_h + 30, labels[row["mechanism"]], 12, weight=700, anchor="middle"))

    legend_y = height - 72
    parts.append(rect(40, legend_y - 12, 14, 14, COLORS["cyan"], rx=3))
    parts.append(text(62, legend_y, TEXT[lang]["fast_finish"], 12))
    legend_x = 260 if lang == "en" else 300
    parts.append(rect(legend_x, legend_y - 12, 14, 14, COLORS["purple"], rx=3))
    parts.append(text(legend_x + 22, legend_y, TEXT[lang]["slow_finish"], 12))
    add_source(parts, lang, width, height)
    return svg_document(width, height, parts)


def load_control_events() -> list[dict[str, str]]:
    with (OUTPUT_DIR / "control-events.csv").open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def timeline_chart(lang: str, mobile: bool) -> str:
    rows = [row for row in load_control_events() if row["repetition"] == "1" and row["mechanism"] in {"unlimited", "semaphore", "rate-limiter"}]
    width, height = (640, 590) if mobile else (1120, 540)
    title = "In-flight pressure over time" if lang == "en" else "Presión en vuelo a lo largo del tiempo"
    subtitle = (
        "One measured repetition, 60 requests. The unbounded client spikes and fails fast; the semaphore holds a ceiling; the limiter spaces starts."
        if lang == "en"
        else "Una repetición medida, 60 requests. El cliente sin límite pica y falla rápido; el semáforo mantiene el techo; el limiter espacia inicios."
    )
    parts: list[str] = []
    header_bottom = add_header(parts, title, subtitle, width)
    left, top = 72, int(max(125, header_bottom + 42))
    chart_w, chart_h = width - left - 45, height - top - 125
    max_t, max_y = 3.8, 60
    for tick in range(0, 5):
        x = left + chart_w * tick / 4
        parts.append(line(x, top, x, top + chart_h, COLORS["grid"]))
        parts.append(text(x, top + chart_h + 24, f"{tick}s", 11, color=COLORS["muted"], anchor="middle"))
    for tick in (0, 10, 30, 60):
        y = top + chart_h - chart_h * tick / max_y
        parts.append(line(left, y, left + chart_w, y, COLORS["grid"]))
        parts.append(text(left - 10, y + 4, str(tick), 11, color=COLORS["muted"], anchor="end"))
    specs = [("unlimited", COLORS["red"], "unlimited" if lang == "en" else "sin límite"), ("semaphore", COLORS["blue"], "Semaphore(10)"), ("rate-limiter", COLORS["green"], "strict limiter" if lang == "en" else "limiter estricto")]
    legend_x = left
    for mechanism, color, label in specs:
        events = [(float(r["start_s"]), float(r["end_s"])) for r in rows if r["mechanism"] == mechanism]
        points = []
        for step in range(0, 761):
            t = step * 0.005
            active = sum(1 for start, end in events if start <= t < end)
            x = left + chart_w * t / max_t
            y = top + chart_h - chart_h * active / max_y
            points.append((x, y, active))
        # Step path: horizontal at each active count, then vertical to the next sample.
        d = [f"M {points[0][0]:.1f} {points[0][1]:.1f}"]
        for (px, py, _), (x, y, _) in zip(points, points[1:]):
            d.append(f"L {x:.1f} {py:.1f} L {x:.1f} {y:.1f}")
        parts.append(f'<path d="{" ".join(d)}" fill="none" stroke="{color}" stroke-width="2.4" stroke-linejoin="round"/>')
        parts.append(rect(legend_x, height - 76, 14, 14, color, rx=3))
        parts.append(text(legend_x + 22, height - 64, label, 12))
        legend_x += 190 if lang == "en" else 205
    ylabel = "requests in flight" if lang == "en" else "requests en vuelo"
    parts.append(text(24, top - 12, ylabel, 11, color=COLORS["muted"]))
    add_source(parts, lang, width, height)
    return svg_document(width, height, parts)


def acquire_wait_chart(lang: str, mobile: bool) -> str:
    rows = [row for row in load_control_events() if row["mechanism"] in {"semaphore", "rate-limiter", "semaphore+rate-limiter"}]
    width, height = (640, 560) if mobile else (1120, 520)
    title = "Where the wait goes" if lang == "en" else "Dónde se va la espera"
    subtitle = (
        "Observed acquire/limiter wait per request in the first repetition. Strict pacing turns throughput into visible queue delay."
        if lang == "en"
        else "Espera observada de acquire/limiter por request en la primera repetición. El pacing estricto convierte throughput en espera visible."
    )
    parts: list[str] = []
    header_bottom = add_header(parts, title, subtitle, width)
    left = 190 if not mobile else 165
    top = int(max(125, header_bottom + 42))
    chart_w, chart_h = width - left - 55, height - top - 125
    max_ms = 3500
    for tick in range(0, 3501, 500):
        x = left + chart_w * tick / max_ms
        parts.append(line(x, top, x, top + chart_h, COLORS["grid"]))
        parts.append(text(x, top + chart_h + 24, f"{tick/1000:.1f}s" if tick else "0", 11, color=COLORS["muted"], anchor="middle"))
    specs = [("semaphore", COLORS["blue"], "Semaphore(10)"), ("rate-limiter", COLORS["green"], "strict limiter" if lang == "en" else "limiter estricto"), ("semaphore+rate-limiter", COLORS["purple"], "combined" if lang == "en" else "combinado")]
    row_h = chart_h / len(specs)
    for idx, (mechanism, color, label) in enumerate(specs):
        values = sorted(float(r["acquire_wait_ms"]) for r in rows if r["mechanism"] == mechanism)
        cy = top + row_h * idx + row_h / 2
        parts.append(text(42, cy + 4, label, 12, weight=700))
        parts.append(line(left, cy, left + chart_w, cy, COLORS["grid"]))
        for j, value in enumerate(values):
            jitter = ((j % 7) - 3) * 2.2
            x = left + chart_w * value / max_ms
            parts.append(f'<circle cx="{x:.1f}" cy="{cy + jitter:.1f}" r="3" fill="{color}" opacity="0.58"/>')
        if values:
            p50 = values[len(values)//2]
            p95 = values[min(len(values)-1, math.ceil(len(values)*0.95)-1)]
            for value, weight in ((p50, 700), (p95, 400)):
                x = left + chart_w * value / max_ms
                parts.append(line(x, cy - 23, x, cy + 23, color, width=2, dash="4 3" if weight == 700 else None))
                if weight == 400:
                    anchor = "end" if value > 3000 else "middle"
                    parts.append(text(x, cy - 30, f"p95 {value/1000:.2f}s", 10, color=color, weight=700, anchor=anchor))
    parts.append(text(left + chart_w / 2, height - 38, "wait before the request may start; dashed/solid markers are p50/p95" if lang == "en" else "espera antes de poder iniciar la request; marcadores discontinuos/sólidos: p50/p95", 11, color=COLORS["muted"], anchor="middle"))
    add_source(parts, lang, width, height)
    return svg_document(width, height, parts)


def main() -> None:
    generators = {
        "asyncio-semaphore-control-matrix": control_chart,
        "asyncio-semaphore-rate-latency": latency_chart,
        "asyncio-semaphore-memory-tasks": memory_chart,
        "asyncio-semaphore-slow-host": slow_host_chart,
        "asyncio-semaphore-inflight-timeline": timeline_chart,
        "asyncio-semaphore-acquire-wait": acquire_wait_chart,
    }
    for name, generator in generators.items():
        for lang in ("en", "es"):
            for mobile in (False, True):
                write_chart(name, lang, mobile, generator(lang, mobile))
    print(f"wrote {len(generators) * 4} SVG charts to {CHART_DIR}")


if __name__ == "__main__":
    main()
