#!/usr/bin/env python3
"""Build the localized SVG evidence charts from lab outputs.

Sources (regenerate first if stale):
  lab/data/cardinality.csv          <- cardinality_experiment.py
  lab/out/multiproc-plain.txt       <- multiproc_experiment.sh
  lab/out/multiproc-aggregated.txt  <- multiproc_experiment.sh
  lab/out/gauge-counter-rate.txt    <- gauge_counter_experiment.py
  lab/out/bucket-misalignment.txt   <- bucket_demo.py

Writes lab/charts/*.svg in EN/ES x desktop/mobile, then the site copies them
to public/assets/images/.
"""

from __future__ import annotations

import csv
import html
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE / "data" / "cardinality.csv"
OUT_DIR = HERE / "charts"

COLORS = {
    "bar": "#2563eb",
    "warn": "#dc2626",
    "warn_light": "#fee2e2",
    "text": "#334155",
    "heading": "#0f172a",
    "muted": "#64748b",
    "grid": "#e2e8f0",
    "panel": "#f8fafc",
}

LABELS = {
    "en": {
        "card_title": "What one unbounded label costs",
        "card_mobile_title": "Cost of one unbounded label",
        "card_subtitle": "prometheus_client exporter scraped by Prometheus 3.0.1 · distinct user_id values",
        "card_mobile_subtitle": "prometheus_client exporter + Prometheus 3.0.1",
        "card_col_series": "series exposed",
        "card_col_scrape": "scrape",
        "card_col_rss": "Prometheus RSS",
        "card_col_rss_mobile": "RSS",
        "card_col_payload": "payload",
        "card_caveat": "RSS grows with head series still warm in the TSDB; a real server keeps paying until they age out.",
        "card_mobile_caveat": "RSS stays high while stale series remain in the TSDB head.",
        "card_source": "Source: lab/data/cardinality.csv",
        "multi_title": "Six scrapes, three workers, twelve requests",
        "multi_mobile_title": "Six scrapes behind gunicorn -w 3",
        "multi_subtitle": "app_requests_total as each scrape reports it · 12 requests spread over 3 gunicorn workers",
        "multi_mobile_subtitle": "app_requests_total per scrape · 12 requests, 3 workers",
        "multi_plain": "plain registry",
        "multi_fixed": "MultiProcessCollector",
        "multi_true": "true total",
        "multi_caveat": "Each scrape lands on a random worker and reports only its partial count; the multiprocess collector aggregates every worker.",
        "multi_mobile_caveat": "Each scrape hits a random worker and reports its partial count.",
        "multi_source": "Source: lab/out/multiproc-plain.txt, lab/out/multiproc-aggregated.txt",
        "scrape_axis": "consecutive scrape",
        "values_suffix": "values",
        "gauge_title": "A gauge posing as a counter, scraped",
        "gauge_mobile_title": "Gauge scraped as a counter",
        "gauge_subtitle": "lab_requests (Gauge, −15 correction every 10s) · query_range every 3s · restart at ~16:42",
        "gauge_mobile_subtitle": "lab_requests Gauge · −15 every 10s · restart mid-run",
        "gauge_restart": "restart: 15s gap, raw value drops 32 → 6",
        "gauge_mobile_restart": "restart 32 → 6",
        "gauge_sawtooth": "−15 corrections show as sawtooth dips",
        "gauge_mobile_sawtooth": "−15 corrections",
        "gauge_axis": "clock time",
        "gauge_caveat": "resets() counts each dip plus the restart (12 vs 1 for a real counter); increase() reports 440 requests for a run that served 197.",
        "gauge_mobile_caveat": "resets() = 12 vs 1 for a real counter; increase() says 440 requests, the run served 197.",
        "gauge_source": "Source: lab/out/gauge-counter-rate.txt",
        "bucket_title": "Same 40 observations, two bucket layouts",
        "bucket_mobile_title": "40 observations, two layouts",
        "bucket_subtitle": "sub-ms observations (0.4–1.9ms) in default vs SLO-matched buckets",
        "bucket_mobile_subtitle": "0.4–1.9ms observations · default vs tuned",
        "bucket_default": "default buckets",
        "bucket_tuned": "SLO-matched buckets",
        "bucket_default_note": "all 40 in the le ≤ 5ms bucket → p99 reports ≈5ms",
        "bucket_mobile_default_note": "40 obs in one bucket → p99 ≈ 5ms",
        "bucket_axis": "observation latency",
        "bucket_caveat": "The default histogram piles every observation into its first bucket, so quantile math sees a single slab; tuned buckets resolve the real 8/16/16 spread.",
        "bucket_mobile_caveat": "Default buckets pile all 40 observations into le ≤ 5ms; tuned buckets resolve 8/16/16.",
        "bucket_source": "Source: lab/out/bucket-misalignment.txt",
    },
    "es": {
        "card_title": "Lo que cuesta una etiqueta sin límite",
        "card_mobile_title": "Costo de una etiqueta sin límite",
        "card_subtitle": "Exporter prometheus_client scrapeado por Prometheus 3.0.1 · valores distintos de user_id",
        "card_mobile_subtitle": "Exporter prometheus_client + Prometheus 3.0.1",
        "card_col_series": "series expuestas",
        "card_col_scrape": "scrape",
        "card_col_rss": "RSS de Prometheus",
        "card_col_rss_mobile": "RSS",
        "card_col_payload": "payload",
        "card_caveat": "El RSS crece con las series aún calientes en el TSDB; un servidor real las paga hasta que expiran.",
        "card_mobile_caveat": "El RSS se mantiene alto mientras las series obsoletas siguen en el head del TSDB.",
        "card_source": "Fuente: lab/data/cardinality.csv",
        "multi_title": "Seis scrapes, tres workers, doce requests",
        "multi_mobile_title": "Seis scrapes detrás de gunicorn -w 3",
        "multi_subtitle": "app_requests_total según lo reporta cada scrape · 12 requests repartidos entre 3 workers de gunicorn",
        "multi_mobile_subtitle": "app_requests_total por scrape · 12 requests, 3 workers",
        "multi_plain": "registry por defecto",
        "multi_fixed": "MultiProcessCollector",
        "multi_true": "total real",
        "multi_caveat": "Cada scrape cae en un worker al azar y reporta solo su cuenta parcial; el collector multiproceso agrega a todos.",
        "multi_mobile_caveat": "Cada scrape cae en un worker al azar y reporta su cuenta parcial.",
        "multi_source": "Fuente: lab/out/multiproc-plain.txt, lab/out/multiproc-aggregated.txt",
        "scrape_axis": "scrape consecutivo",
        "values_suffix": "valores",
        "gauge_title": "Un gauge haciéndose pasar por counter, scrapeado",
        "gauge_mobile_title": "Gauge scrapeado como counter",
        "gauge_subtitle": "lab_requests (Gauge, corrección −15 cada 10s) · query_range cada 3s · reinicio ~16:42",
        "gauge_mobile_subtitle": "lab_requests Gauge · −15 cada 10s · reinicio a mitad",
        "gauge_restart": "reinicio: hueco de 15s, el valor cae 32 → 6",
        "gauge_mobile_restart": "reinicio 32 → 6",
        "gauge_sawtooth": "las correcciones −15 se ven como dientes de sierra",
        "gauge_mobile_sawtooth": "correcciones −15",
        "gauge_axis": "hora del scrape",
        "gauge_caveat": "resets() cuenta cada bajada más el reinicio (12 contra 1 de un counter real); increase() reporta 440 requests para un run que sirvió 197.",
        "gauge_mobile_caveat": "resets() = 12 contra 1 de un counter real; increase() dice 440 requests, el run sirvió 197.",
        "gauge_source": "Fuente: lab/out/gauge-counter-rate.txt",
        "bucket_title": "Las mismas 40 observaciones, dos layouts de buckets",
        "bucket_mobile_title": "40 observaciones, dos layouts",
        "bucket_subtitle": "observaciones sub-ms (0,4–1,9ms) en buckets por defecto vs afinados al SLO",
        "bucket_mobile_subtitle": "observaciones 0,4–1,9ms · default vs afinados",
        "bucket_default": "buckets por defecto",
        "bucket_tuned": "buckets afinados al SLO",
        "bucket_default_note": "las 40 en el bucket le ≤ 5ms → p99 reporta ≈5ms",
        "bucket_mobile_default_note": "40 obs en un bucket → p99 ≈ 5ms",
        "bucket_axis": "latencia de la observación",
        "bucket_caveat": "El histograma por defecto apila todas las observaciones en su primer bucket y el cálculo de cuantiles ve un solo bloque; los buckets afinados resuelven el reparto real 8/16/16.",
        "bucket_mobile_caveat": "Los buckets por defecto apilan las 40 observaciones en le ≤ 5ms; los afinados resuelven 8/16/16.",
        "bucket_source": "Fuente: lab/out/bucket-misalignment.txt",
    },
}


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def text(x: float, y: float, content: str, size: int, color: str,
         weight: int = 400, anchor: str = "start") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="Inter, ui-sans-serif, system-ui, sans-serif" '
        f'font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{esc(content)}</text>'
    )


def wrap_note(note: str, width: int) -> list[str]:
    words = note.split()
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


def load_cardinality() -> list[dict[str, float]]:
    with DATA.open(encoding="utf-8", newline="") as handle:
        return [
            {
                "n": int(row["label_values"]),
                "series": float(row["samples_scraped"]),
                "scrape_ms": float(row["scrape_seconds"]) * 1000,
                "rss_mb": float(row["prometheus_rss_bytes"]) / 1e6,
                "payload_kb": float(row["payload_bytes"]) / 1000,
            }
            for row in csv.DictReader(handle)
        ]


def load_multiproc() -> tuple[list[float], list[float]]:
    def scrapes(path: Path) -> list[float]:
        block = path.read_text(encoding="utf-8").split("scrapes:")[-1]
        return [float(v) for v in re.findall(r"^\s*(\d+\.\d+)\s*$", block, re.M)]

    plain = scrapes(HERE / "out" / "multiproc-plain.txt")
    aggregated = scrapes(HERE / "out" / "multiproc-aggregated.txt")
    return plain, aggregated


def load_gauge() -> list[tuple[float, float]]:
    """Parse the raw query_range series from gauge-counter-rate.txt.

    Returns (seconds since first sample, value) pairs so the chart can place
    the restart gap on a real time axis instead of faking evenly-spaced points.
    """
    lines = (HERE / "out" / "gauge-counter-rate.txt").read_text(encoding="utf-8")
    samples = re.findall(r"^\s{2}(\d{2}):(\d{2}):(\d{2})\s+(\d+)\s*$", lines, re.M)
    points = [(int(h) * 3600 + int(m) * 60 + int(s), float(v)) for h, m, s, v in samples]
    t0 = points[0][0]
    return [(t - t0, v) for t, v in points]


def load_buckets() -> tuple[list[tuple[str, float]], list[tuple[str, float]]]:
    """Parse cumulative bucket lines from bucket-misalignment.txt.

    Returns (le, cumulative_count) per histogram, keeping le order.
    """
    lines = (HERE / "out" / "bucket-misalignment.txt").read_text(encoding="utf-8")

    def buckets(metric: str) -> list[tuple[str, float]]:
        return [
            (le, float(count))
            for le, count in re.findall(
                rf"{metric}_bucket{{le=\"([^\"]+)\"}} (\d+\.?\d*)", lines
            )
            if le != "+Inf"
        ]

    return buckets("lab_default_duration_seconds"), buckets("lab_tuned_duration_seconds")


def fmt_series(n: float) -> str:
    return f"{int(n):,}"


def fmt_ms(ms: float) -> str:
    return f"{ms / 1000:.2f}s" if ms >= 1000 else f"{ms:.0f}ms"


def render_cardinality(rows: list[dict[str, float]], lang: str, mobile: bool) -> str:
    labels = LABELS[lang]
    width = 430 if mobile else 980
    height = 560 if mobile else 520
    left = 86 if mobile else 96
    right = 210 if mobile else 390
    top = 148 if mobile else 150
    row_height = 56 if mobile else 52
    bar_height = 20 if mobile else 22
    max_bar = width - left - right

    title = labels["card_mobile_title" if mobile else "card_title"]
    subtitle = labels["card_mobile_subtitle" if mobile else "card_subtitle"]
    caveat = labels["card_mobile_caveat" if mobile else "card_caveat"]
    source = labels["card_source"]

    baseline_rss = rows[0]["rss_mb"]
    max_series = max(r["series"] for r in rows)
    max_scrape = max(r["scrape_ms"] for r in rows)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(title)}</title>',
        f'<desc id="desc">{esc(subtitle + ". " + caveat)}</desc>',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(28, 44, title, 21 if mobile else 28, COLORS["heading"], 700),
        text(28, 70, subtitle, 12 if mobile else 14, COLORS["muted"]),
    ]

    header_y = top - 26
    scrape_x = width - 190 if mobile else width - 330
    payload_x = width - 180
    parts.append(text(left, header_y, labels["card_col_series"], 11, COLORS["muted"], 650))
    parts.append(text(scrape_x, header_y, labels["card_col_scrape"], 11, COLORS["muted"], 650))
    if not mobile:
        parts.append(text(payload_x, header_y, labels["card_col_payload"], 11, COLORS["muted"], 650))
    parts.append(text(width - 30, header_y, labels["card_col_rss_mobile" if mobile else "card_col_rss"], 11, COLORS["muted"], 650, anchor="end"))

    for index, row in enumerate(rows):
        y = top + index * row_height
        if index % 2 == 0:
            parts.append(
                f'<rect x="20" y="{y - 16}" width="{width - 40}" height="{row_height - 8}" rx="6" fill="#fbfdff"/>'
            )
        n = row["n"]
        n_label = f"{n:,} {labels['values_suffix']}" if n >= 1000 else f"{n} {labels['values_suffix']}"
        parts.append(text(left - 12, y + 6, n_label, 11 if mobile else 12, COLORS["text"], 600, anchor="end"))

        bar_w = max(max_bar * row["series"] / max_series, 2)
        hot = row["scrape_ms"] > 1000
        color = COLORS["warn"] if hot else COLORS["bar"]
        parts.append(f'<rect x="{left}" y="{y - 8}" width="{max_bar}" height="{bar_height}" rx="4" fill="{COLORS["panel"]}"/>')
        parts.append(f'<rect x="{left}" y="{y - 8}" width="{bar_w:.1f}" height="{bar_height}" rx="4" fill="{color}"/>')
        parts.append(text(left + 6, y + 6, fmt_series(row["series"]), 10 if mobile else 11, "#ffffff" if bar_w > 90 else COLORS["text"], 650))

        scrape_color = COLORS["warn"] if hot else COLORS["text"]
        parts.append(text(scrape_x, y + 6, fmt_ms(row["scrape_ms"]), 11 if mobile else 12, scrape_color, 650))
        if not mobile:
            kb = row["payload_kb"]
            payload_label = f"{kb / 1000:.1f}MB" if kb >= 1000 else f"{kb:.1f}KB"
            parts.append(text(payload_x, y + 6, payload_label, 12, COLORS["warn"] if kb >= 1000 else COLORS["text"], 650))
        delta = row["rss_mb"] - baseline_rss
        rss_label = f"+{delta:.0f} MB" if delta >= 1 else f"{row['rss_mb']:.0f} MB"
        parts.append(text(width - 30, y + 6, rss_label, 11 if mobile else 12, COLORS["warn"] if delta > 50 else COLORS["text"], 650, anchor="end"))

    foot_y = top + row_height * len(rows) + 28
    max_note = f"{fmt_ms(max_scrape)}"
    note_lines = wrap_note(caveat, 46 if mobile else 96)
    for offset, line in enumerate(note_lines):
        parts.append(text(28, foot_y + offset * 18, line, 11 if mobile else 12, COLORS["muted"]))
    parts.append(text(28, foot_y + len(note_lines) * 18 + 12, source, 10 if mobile else 11, COLORS["muted"]))
    parts.append("</svg>")
    return "\n".join(parts)


def render_multiproc(plain: list[float], aggregated: list[float], lang: str, mobile: bool) -> str:
    labels = LABELS[lang]
    width = 430 if mobile else 980
    height = 500 if mobile else 500
    left = 56 if mobile else 72
    right = 30 if mobile else 40
    top = 128 if mobile else 130
    bottom = 140 if mobile else 130
    plot_w = width - left - right
    plot_h = height - top - bottom
    n = len(plain)
    y_max = max(max(aggregated), max(plain)) + 2

    title = labels["multi_mobile_title" if mobile else "multi_title"]
    subtitle = labels["multi_mobile_subtitle" if mobile else "multi_subtitle"]
    caveat = labels["multi_mobile_caveat" if mobile else "multi_caveat"]
    source = labels["multi_source"]

    def px(i: int) -> float:
        return left + plot_w * i / (n - 1)

    def py(v: float) -> float:
        return top + plot_h * (1 - v / y_max)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(title)}</title>',
        f'<desc id="desc">{esc(subtitle + ". " + caveat)}</desc>',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(28, 44, title, 21 if mobile else 28, COLORS["heading"], 700),
        text(28, 70, subtitle, 12 if mobile else 14, COLORS["muted"]),
    ]

    for tick in (0, 4, 8, 12):
        y = py(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{COLORS["grid"]}" stroke-width="1"/>')
        parts.append(text(left - 10, y + 4, str(tick), 11, COLORS["muted"], anchor="end"))
    for i in range(n):
        parts.append(text(px(i), top + plot_h + 22, str(i + 1), 11, COLORS["muted"], anchor="middle"))
    parts.append(text(width - right, top + plot_h + 42, labels["scrape_axis"], 10, COLORS["muted"], anchor="end"))

    true_y = py(12)
    parts.append(
        f'<line x1="{left}" y1="{true_y:.1f}" x2="{width - right}" y2="{true_y:.1f}" '
        f'stroke="{COLORS["muted"]}" stroke-width="1.5" stroke-dasharray="6 5"/>'
    )
    parts.append(text(width - right - 6, true_y - 8, f"{labels['multi_true']} = 12", 11 if mobile else 12, COLORS["muted"], 650, anchor="end"))

    def polyline(values: list[float], color: str, width_px: float) -> str:
        pts = " ".join(f"{px(i):.1f},{py(v):.1f}" for i, v in enumerate(values))
        dots = "".join(
            f'<circle cx="{px(i):.1f}" cy="{py(v):.1f}" r="4" fill="{color}"/>'
            for i, v in enumerate(values)
        )
        return f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{width_px}"/>' + dots

    parts.append(polyline(plain, COLORS["warn"], 2.5))
    parts.append(polyline(aggregated, COLORS["bar"], 2.5))

    legend_y = top - 34
    lx = left
    for color, key in ((COLORS["warn"], "multi_plain"), (COLORS["bar"], "multi_fixed")):
        parts.append(f'<rect x="{lx}" y="{legend_y - 11}" width="14" height="14" rx="4" fill="{color}"/>')
        label = labels[key]
        parts.append(text(lx + 20, legend_y, label, 11 if mobile else 12, COLORS["text"], 600))
        lx += 20 + len(label) * (6.4 if mobile else 7.4) + 26

    note_y = top + plot_h + 66
    for offset, line in enumerate(wrap_note(caveat, 48 if mobile else 100)):
        parts.append(text(28, note_y + offset * 18, line, 11 if mobile else 12, COLORS["muted"]))
    parts.append(text(28, note_y + len(wrap_note(caveat, 48 if mobile else 100)) * 18 + 10, source, 10, COLORS["muted"]))
    parts.append("</svg>")
    return "\n".join(parts)


def render_gauge(points: list[tuple[float, float]], lang: str, mobile: bool) -> str:
    labels = LABELS[lang]
    width = 430 if mobile else 980
    height = 480 if mobile else 460
    left = 46 if mobile else 60
    right = 26 if mobile else 40
    top = 128 if mobile else 130
    bottom = 150 if mobile else 130
    plot_w = width - left - right
    plot_h = height - top - bottom
    t_end = points[-1][0]
    y_max = max(v for _, v in points) + 6

    title = labels["gauge_mobile_title" if mobile else "gauge_title"]
    subtitle = labels["gauge_mobile_subtitle" if mobile else "gauge_subtitle"]
    caveat = labels["gauge_mobile_caveat" if mobile else "gauge_caveat"]

    def px(t: float) -> float:
        return left + plot_w * t / t_end

    def py(v: float) -> float:
        return top + plot_h * (1 - v / y_max)

    restart_start, restart_end = 45.0, 60.0

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(title)}</title>',
        f'<desc id="desc">{esc(subtitle + ". " + caveat)}</desc>',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(28, 44, title, 21 if mobile else 28, COLORS["heading"], 700),
        text(28, 70, subtitle, 12 if mobile else 14, COLORS["muted"]),
    ]

    for tick in (0, 10, 20, 30, 40):
        y = py(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{COLORS["grid"]}" stroke-width="1"/>')
        parts.append(text(left - 8, y + 4, str(tick), 11, COLORS["muted"], anchor="end"))

    rx1, rx2 = px(restart_start), px(restart_end)
    parts.append(
        f'<rect x="{rx1:.1f}" y="{top}" width="{rx2 - rx1:.1f}" height="{plot_h}" fill="{COLORS["warn_light"]}"/>'
    )
    parts.append(
        text((rx1 + rx2) / 2, top - 12, labels["gauge_mobile_restart" if mobile else "gauge_restart"], 10 if mobile else 11, COLORS["warn"], 650, anchor="middle")
    )

    x_labels = [(0, "16:41:09"), (45, "16:41:54"), (105, "16:42:54")] if mobile else [
        (0, "16:41:09"), (30, "16:41:39"), (60, "16:42:09"), (90, "16:42:39"), (105, "16:42:54"),
    ]
    for t, label in x_labels:
        parts.append(text(px(t), top + plot_h + 22, label, 10 if mobile else 11, COLORS["muted"], anchor="middle"))
    parts.append(text(width - right, top + plot_h + 42, labels["gauge_axis"], 10, COLORS["muted"], anchor="end"))

    leg1 = [(t, v) for t, v in points if t <= restart_start]
    leg2 = [(t, v) for t, v in points if t >= restart_end]
    for leg in (leg1, leg2):
        pts = " ".join(f"{px(t):.1f},{py(v):.1f}" for t, v in leg)
        parts.append(f'<polyline points="{pts}" fill="none" stroke="{COLORS["warn"]}" stroke-width="2.5"/>')
        for t, v in leg:
            parts.append(f'<circle cx="{px(t):.1f}" cy="{py(v):.1f}" r="3.5" fill="{COLORS["warn"]}"/>')

    parts.append(
        text(px(22), py(4), labels["gauge_mobile_sawtooth" if mobile else "gauge_sawtooth"], 10 if mobile else 11, COLORS["muted"], 600, anchor="middle")
    )

    note_y = top + plot_h + 66
    note_lines = wrap_note(caveat, 48 if mobile else 100)
    for offset, line in enumerate(note_lines):
        parts.append(text(28, note_y + offset * 18, line, 11 if mobile else 12, COLORS["muted"]))
    parts.append(text(28, note_y + len(note_lines) * 18 + 10, labels["gauge_source"], 10, COLORS["muted"]))
    parts.append("</svg>")
    return "\n".join(parts)


def render_buckets(default_b: list[tuple[str, float]], tuned_b: list[tuple[str, float]], lang: str, mobile: bool) -> str:
    labels = LABELS[lang]
    width = 430 if mobile else 980
    height = 480 if mobile else 470
    left = 48 if mobile else 60
    right = 26 if mobile else 40
    top = 148 if mobile else 150
    bottom = 130 if mobile else 118
    plot_w = width - left - right
    plot_h = height - top - bottom
    ms_max = 5.0
    y_max = 40.0

    title = labels["bucket_mobile_title" if mobile else "bucket_title"]
    subtitle = labels["bucket_mobile_subtitle" if mobile else "bucket_subtitle"]
    caveat = labels["bucket_mobile_caveat" if mobile else "bucket_caveat"]
    default_note = labels["bucket_mobile_default_note" if mobile else "bucket_default_note"]

    def px(ms: float) -> float:
        return left + plot_w * ms / ms_max

    def py(v: float) -> float:
        return top + plot_h * (1 - v / y_max)

    def marginal(buckets: list[tuple[str, float]]) -> list[tuple[float, float, float]]:
        edges = [float(le) * 1000 for le, _ in buckets]
        counts = [c for _, c in buckets]
        out = []
        prev_edge, prev_count = 0.0, 0.0
        for edge, count in zip(edges, counts):
            out.append((prev_edge, edge, count - prev_count))
            prev_edge, prev_count = edge, count
        return out

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(title)}</title>',
        f'<desc id="desc">{esc(subtitle + ". " + caveat)}</desc>',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(28, 44, title, 21 if mobile else 28, COLORS["heading"], 700),
        text(28, 70, subtitle, 12 if mobile else 14, COLORS["muted"]),
    ]

    for tick in (0, 10, 20, 30, 40):
        y = py(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{COLORS["grid"]}" stroke-width="1"/>')
        parts.append(text(left - 8, y + 4, str(tick), 11, COLORS["muted"], anchor="end"))
    for ms in (0, 1, 2, 3, 4, 5):
        parts.append(text(px(ms), top + plot_h + 22, f"{ms}ms", 10 if mobile else 11, COLORS["muted"], anchor="middle"))
    parts.append(text(width - right, top + plot_h + 42, labels["bucket_axis"], 10, COLORS["muted"], anchor="end"))

    slab_x1, slab_x2 = px(0.0), px(5.0)
    parts.append(
        f'<rect x="{slab_x1:.1f}" y="{py(40):.1f}" width="{slab_x2 - slab_x1:.1f}" height="{plot_h:.1f}" '
        f'rx="4" fill="{COLORS["warn_light"]}" stroke="{COLORS["warn"]}" stroke-width="1.5"/>'
    )
    parts.append(text((slab_x1 + slab_x2) / 2, py(40) - 10, default_note, 11 if mobile else 12, COLORS["warn"], 650, anchor="middle"))

    for lo, hi, count in marginal(tuned_b):
        if count <= 0:
            continue
        x1, x2 = px(lo) + 3, px(hi) - 3
        parts.append(
            f'<rect x="{x1:.1f}" y="{py(count):.1f}" width="{x2 - x1:.1f}" height="{plot_h * count / y_max:.1f}" rx="4" fill="{COLORS["bar"]}"/>'
        )
        parts.append(text((x1 + x2) / 2, py(count) - 8, str(int(count)), 11 if mobile else 12, COLORS["bar"], 700, anchor="middle"))

    legend_y = top - 34
    lx = left
    for color, key, hollow in ((COLORS["warn"], "bucket_default", True), (COLORS["bar"], "bucket_tuned", False)):
        if hollow:
            parts.append(f'<rect x="{lx}" y="{legend_y - 11}" width="14" height="14" rx="4" fill="{COLORS["warn_light"]}" stroke="{color}" stroke-width="1.5"/>')
        else:
            parts.append(f'<rect x="{lx}" y="{legend_y - 11}" width="14" height="14" rx="4" fill="{color}"/>')
        label = labels[key]
        parts.append(text(lx + 20, legend_y, label, 11 if mobile else 12, COLORS["text"], 600))
        lx += 20 + len(label) * (6.4 if mobile else 7.4) + 26

    note_y = top + plot_h + 66
    note_lines = wrap_note(caveat, 48 if mobile else 100)
    for offset, line in enumerate(note_lines):
        parts.append(text(28, note_y + offset * 18, line, 11 if mobile else 12, COLORS["muted"]))
    parts.append(text(28, note_y + len(note_lines) * 18 + 10, labels["bucket_source"], 10, COLORS["muted"]))
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> int:
    rows = load_cardinality()
    plain, aggregated = load_multiproc()
    gauge_pts = load_gauge()
    default_b, tuned_b = load_buckets()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for lang in ("en", "es"):
        suffix = "" if lang == "en" else ".es"
        for mobile in (False, True):
            variant = "-mobile" if mobile else ""
            (OUT_DIR / f"prom-python-cardinality{variant}{suffix}.svg").write_text(
                render_cardinality(rows, lang, mobile), encoding="utf-8"
            )
            (OUT_DIR / f"prom-python-multiproc{variant}{suffix}.svg").write_text(
                render_multiproc(plain, aggregated, lang, mobile), encoding="utf-8"
            )
            (OUT_DIR / f"prom-python-gauge{variant}{suffix}.svg").write_text(
                render_gauge(gauge_pts, lang, mobile), encoding="utf-8"
            )
            (OUT_DIR / f"prom-python-buckets{variant}{suffix}.svg").write_text(
                render_buckets(default_b, tuned_b, lang, mobile), encoding="utf-8"
            )
    for path in sorted(OUT_DIR.iterdir()):
        print(path.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
