#!/usr/bin/env python3
"""Build the localized SVG evidence charts from lab outputs.

Sources (regenerate first if stale):
  lab/data/cardinality.csv          <- cardinality_experiment.py
  lab/out/multiproc-plain.txt       <- multiproc_experiment.sh
  lab/out/multiproc-aggregated.txt  <- multiproc_experiment.sh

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


def fmt_series(n: float) -> str:
    return f"{int(n):,}"


def fmt_ms(ms: float) -> str:
    return f"{ms / 1000:.2f}s" if ms >= 1000 else f"{ms:.0f}ms"


def render_cardinality(rows: list[dict[str, float]], lang: str, mobile: bool) -> str:
    labels = LABELS[lang]
    width = 430 if mobile else 980
    height = 560 if mobile else 520
    left = 86 if mobile else 96
    right = 210 if mobile else 300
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
    parts.append(text(left, header_y, labels["card_col_series"], 11, COLORS["muted"], 650))
    parts.append(text(width - 190, header_y, labels["card_col_scrape"], 11, COLORS["muted"], 650))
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
        parts.append(text(width - 190, y + 6, fmt_ms(row["scrape_ms"]), 11 if mobile else 12, scrape_color, 650))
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


def main() -> int:
    rows = load_cardinality()
    plain, aggregated = load_multiproc()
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
    for path in sorted(OUT_DIR.iterdir()):
        print(path.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
