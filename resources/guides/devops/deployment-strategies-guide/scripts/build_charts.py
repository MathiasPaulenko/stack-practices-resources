#!/usr/bin/env python3
"""Build localized SVG charts from the experiment JSON."""

import argparse
import html
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

COLORS = {
    "rolling": "#2563eb",
    "bluegreen": "#d97706",
    "canary": "#059669",
    "text": "#334155",
    "heading": "#0f172a",
    "muted": "#64748b",
    "grid": "#e2e8f0",
    "range": "#475569",
}

COPY = {
    "en": {
        "title": "One bad release, three containment paths",
        "mobile_title": "Three ways to contain a bad release",
        "subtitle": "Median of 10 local kind runs per arm · 30 rps · every third request on v2 fails · measured {date}",
        "mobile_subtitle": "Median of 10 kind runs · 30 rps · measured {date}",
        "failures": "User-visible failures",
        "failure_axis": "failed requests, median with min–max range",
        "containment": "Time until no v2 responses",
        "containment_axis": "seconds from bad-release trigger",
        "mobile_containment_axis": "seconds from trigger",
        "labels": {"rolling": "Rolling", "bluegreen": "Blue-green", "canary": "Automated canary"},
        "share": "peak v2 share {share:.0f}%",
        "capacity": "capacity {capacity:.2f}×",
        "note": "Rolling and blue-green use the same scripted detector; the canary uses Argo Rollouts + Prometheus with the same threshold. Local relative comparison, not production timing.",
        "mobile_note": "Scripted detector for rolling/blue-green; Argo + Prometheus for canary. Local relative comparison.",
    },
    "es": {
        "title": "Una release defectuosa, tres formas de contenerla",
        "mobile_title": "Tres formas de contener una release mala",
        "subtitle": "Mediana de 10 corridas locales en kind por brazo · 30 rps · una de cada tres requests de v2 falla · medición {date}",
        "mobile_subtitle": "Mediana de 10 corridas en kind · 30 rps · medición {date}",
        "failures": "Fallos visibles para usuarios",
        "failure_axis": "respuestas fallidas, mediana con rango mín–máx",
        "containment": "Tiempo hasta cero respuestas de v2",
        "containment_axis": "segundos desde activar la release defectuosa",
        "mobile_containment_axis": "segundos desde el disparo",
        "labels": {"rolling": "Rolling", "bluegreen": "Blue-green", "canary": "Canary automatizado"},
        "share": "pico de v2 {share:.0f}%",
        "capacity": "capacidad {capacity:.2f}×",
        "note": "Rolling y blue-green usan el mismo detector programado; el canary usa Argo Rollouts + Prometheus con el mismo umbral. Comparación local relativa; no son tiempos de producción.",
        "mobile_note": "Detector programado en rolling/blue-green; Argo + Prometheus en canary. Comparación local relativa.",
    },
}

ARMS = ["rolling", "bluegreen", "canary"]


def esc(value):
    return html.escape(str(value), quote=True)


def text(x, y, value, size=11, fill=None, anchor=None, weight=None):
    fill = fill or COLORS["text"]
    attrs = f'x="{x}" y="{y}" font-family="Inter,Arial,sans-serif" font-size="{size}" fill="{fill}"'
    if anchor:
        attrs += f' text-anchor="{anchor}"'
    if weight:
        attrs += f' font-weight="{weight}"'
    return f"<text {attrs}>{esc(value)}</text>"


def fmt(value, unit="", lang="en"):
    rendered = f"{value:.2f}".rstrip("0").rstrip(".")
    if lang == "es":
        rendered = rendered.replace(".", ",")
    return rendered + unit


def metric_rows(payload, metric):
    rows = []
    for arm in ARMS:
        stats = payload["summary"][arm][metric]
        run_summary = payload["summary"][arm]
        rows.append({
            "arm": arm,
            "median": stats["median"],
            "min": stats["min"],
            "max": stats["max"],
            "share": run_summary["max_v2_share_pct"]["median"],
            "capacity": run_summary["measured_peak_capacity_vs_serving"]["median"],
        })
    return rows


def nice_max(value):
    if value <= 10:
        return math.ceil(value)
    return int(math.ceil(value / 5.0) * 5)


def svg(width, height, aria, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(aria)}">'
        f'<rect width="100%" height="100%" fill="#fff"/>{body}</svg>\n'
    )


def whisker(x, y, scale, row, color):
    x_min = x + row["min"] * scale
    x_med = x + row["median"] * scale
    x_max = x + row["max"] * scale
    width = max(2, x_med - x)
    body = f'<line x1="{x_min}" y1="{y + 8}" x2="{x_max}" y2="{y + 8}" stroke="{COLORS["range"]}" stroke-width="2"/>'
    body += f'<line x1="{x_min}" y1="{y + 3}" x2="{x_min}" y2="{y + 13}" stroke="{COLORS["range"]}" stroke-width="2"/>'
    body += f'<line x1="{x_max}" y1="{y + 3}" x2="{x_max}" y2="{y + 13}" stroke="{COLORS["range"]}" stroke-width="2"/>'
    body += f'<rect x="{x}" y="{y}" width="{width}" height="16" rx="3" fill="{color}"/>'
    return body


def render_desktop(payload, lang):
    c = COPY[lang]
    width, height = 980, 470
    date = payload["metadata"]["generated_at"][:10]
    failures = metric_rows(payload, "v2_error_requests")
    times = metric_rows(payload, "trigger_to_last_v2_s")
    max_fail = nice_max(max(row["max"] for row in failures))
    max_time = nice_max(max(row["max"] for row in times))
    fail_x, fail_w = 225, 250
    time_x, time_w = 595, 290
    fail_scale = fail_w / max_fail
    time_scale = time_w / max_time
    row_ys = [158, 238, 318]

    body = text(24, 34, c["title"], 21, COLORS["heading"], weight=700)
    body += text(24, 58, c["subtitle"].replace("{date}", date), 11, COLORS["muted"])
    body += text(fail_x, 108, c["failures"], 13, COLORS["heading"], weight=700)
    body += text(fail_x, 126, c["failure_axis"], 10, COLORS["muted"])
    body += text(time_x, 108, c["containment"], 13, COLORS["heading"], weight=700)
    body += text(time_x, 126, c["containment_axis"], 10, COLORS["muted"])

    for x, width_bar, max_value, unit in [(fail_x, fail_w, max_fail, ""), (time_x, time_w, max_time, "s")]:
        step = 10 if max_value > 20 else 5
        tick = 0
        while tick <= max_value:
            tx = x + tick * (width_bar / max_value)
            body += f'<line x1="{tx}" y1="140" x2="{tx}" y2="382" stroke="{COLORS["grid"]}" stroke-width="1"/>'
            body += text(tx, 398, f"{tick}{unit}", 10, COLORS["muted"], anchor="middle")
            tick += step

    for index, arm in enumerate(ARMS):
        y = row_ys[index]
        fail = failures[index]
        duration = times[index]
        color = COLORS[arm]
        body += text(24, y - 4, c["labels"][arm], 13, COLORS["heading"], weight=700)
        body += text(24, y + 14, c["share"].format(share=fail["share"]), 10, COLORS["muted"])
        body += text(24, y + 30, c["capacity"].format(capacity=fail["capacity"]), 10, COLORS["muted"])
        body += whisker(fail_x, y, fail_scale, fail, color)
        body += text(fail_x + fail["max"] * fail_scale + 8, y + 12, fmt(fail["median"], lang=lang), 11, COLORS["heading"], weight=700)
        body += whisker(time_x, y, time_scale, duration, color)
        body += text(time_x + duration["max"] * time_scale + 8, y + 12, fmt(duration["median"], "s", lang), 11, COLORS["heading"], weight=700)

    body += text(24, 435, c["note"], 10, COLORS["muted"])
    return svg(width, height, c["title"], body)


def render_mobile(payload, lang):
    c = COPY[lang]
    width, height = 420, 620
    date = payload["metadata"]["generated_at"][:10]
    failures = metric_rows(payload, "v2_error_requests")
    times = metric_rows(payload, "trigger_to_last_v2_s")
    bar_x, bar_w = 136, 202

    body = text(18, 32, c["mobile_title"], 18, COLORS["heading"], weight=700)
    body += text(18, 54, c["mobile_subtitle"].replace("{date}", date), 10, COLORS["muted"])

    def panel(rows, metric_max, start_y, title, axis, unit):
        scale = bar_w / metric_max
        out = text(18, start_y, title, 13, COLORS["heading"], weight=700)
        out += text(18, start_y + 17, axis, 10, COLORS["muted"])
        for tick in range(0, metric_max + 1, 10 if metric_max > 20 else 5):
            tx = bar_x + tick * scale
            out += f'<line x1="{tx}" y1="{start_y + 34}" x2="{tx}" y2="{start_y + 218}" stroke="{COLORS["grid"]}" stroke-width="1"/>'
            out += text(tx, start_y + 232, f"{tick}{unit}", 9, COLORS["muted"], anchor="middle")
        for index, row in enumerate(rows):
            y = start_y + 52 + index * 58
            color = COLORS[row["arm"]]
            out += text(18, y + 7, c["labels"][row["arm"]], 11, COLORS["heading"], weight=700)
            out += text(18, y + 22, c["share"].format(share=row["share"]), 9, COLORS["muted"])
            out += whisker(bar_x, y, scale, row, color)
            out += text(bar_x + row["max"] * scale + 6, y + 12, fmt(row["median"], unit, lang), 10, COLORS["heading"], weight=700)
        return out

    max_fail = nice_max(max(row["max"] for row in failures))
    max_time = nice_max(max(row["max"] for row in times))
    body += panel(failures, max_fail, 88, c["failures"], c["failure_axis"], "")
    body += panel(times, max_time, 348, c["containment"], c["mobile_containment_axis"], "s")
    note_parts = c["mobile_note"].split(". ", 1)
    body += text(18, 590, note_parts[0] + ".", 9, COLORS["muted"])
    if len(note_parts) > 1:
        body += text(18, 604, note_parts[1], 9, COLORS["muted"])
    return svg(width, height, c["mobile_title"], body)


def render(payload, lang="en", mobile=False):
    return render_mobile(payload, lang) if mobile else render_desktop(payload, lang)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(ROOT / "results" / "deployment-strategies-measurements.json"))
    parser.add_argument("--output-dir", default=str(ROOT / "results" / "charts"))
    args = parser.parse_args()

    payload = json.loads(Path(args.input).read_text(encoding="utf-8"))
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for lang in ("en", "es"):
        for mobile in (False, True):
            suffix = "mobile" if mobile else "desktop"
            path = output_dir / f"deployment-control-loop-{lang}-{suffix}.svg"
            path.write_text(render(payload, lang, mobile), encoding="utf-8")
            print(path)


if __name__ == "__main__":
    main()
