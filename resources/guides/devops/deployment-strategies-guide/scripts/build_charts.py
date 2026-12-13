#!/usr/bin/env python3
"""Build localized SVG charts from the experiment JSON."""

import argparse
import html
import json
import math
import statistics
from pathlib import Path

from run_experiment import SERVING_REPLICAS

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

TRAFFIC_COPY = {
    "en": {
        "title": "Measured traffic, second by second",
        "mobile_title": "Measured traffic by second",
        "subtitle": "Stacked one-second buckets from raw request logs · representative runs closest to the median zero-v2 time · 30 rps target",
        "mobile_subtitle": "Raw one-second buckets · representative median runs · 30 rps target",
        "stable": "stable v1 responses",
        "v2ok": "v2 responses without error",
        "v2err": "v2 HTTP 500 responses",
        "mobile_stable": "stable v1",
        "mobile_v2ok": "v2 without error",
        "mobile_v2err": "v2 HTTP 500",
        "detection": "detection",
        "zero": "zero v2",
        "responses": "responses/s",
        "seconds": "seconds from trigger",
        "run": "run {run}",
        "errors": "{errors} failed v2",
        "note_runs": "Representative runs: rolling {rolling}, blue-green {bluegreen}, canary {canary}.",
        "note_meaning": "Gray traffic after the zero-v2 marker shows the reversal; red segments are failed v2 responses.",
        "mobile_note": "Representative median runs. Gray traffic after zero v2 shows reversal.",
    },
    "es": {
        "title": "Tráfico medido, segundo a segundo",
        "mobile_title": "Tráfico medido por segundo",
        "subtitle": "Intervalos de un segundo apilados desde logs crudos · corridas representativas más cercanas a la mediana de cero v2 · objetivo de 30 rps",
        "mobile_subtitle": "Intervalos crudos de un segundo · corridas medianas representativas · objetivo de 30 rps",
        "stable": "respuestas estables de v1",
        "v2ok": "respuestas v2 sin error",
        "v2err": "respuestas v2 HTTP 500",
        "mobile_stable": "v1 estable",
        "mobile_v2ok": "v2 sin error",
        "mobile_v2err": "v2 HTTP 500",
        "detection": "detección",
        "zero": "cero v2",
        "responses": "respuestas/s",
        "seconds": "segundos desde el disparo",
        "run": "corrida {run}",
        "errors": "{errors} v2 fallidas",
        "note_runs": "Corridas representativas: rolling {rolling}, blue-green {bluegreen}, canary {canary}.",
        "note_meaning": "El tráfico gris tras el marcador de cero v2 muestra la reversión; los segmentos rojos son respuestas v2 fallidas.",
        "mobile_note": "Corridas medianas representativas. El gris tras cero v2 muestra la reversión.",
    },
}

CAPACITY_COPY = {
    "en": {
        "title": "Allocated capacity during the same runs",
        "mobile_title": "Capacity during the same runs",
        "subtitle": "Total pods normalized to serving baseline · raw pod-count samples · same representative median runs",
        "mobile_subtitle": "Pods vs serving baseline · raw samples · same median runs",
        "detection": "detection",
        "zero": "zero v2",
        "run": "run {run}",
        "peak": "peak {peak}×",
        "mean": "15s mean {mean}×",
        "baseline_axis": "× serving baseline",
        "seconds": "seconds from trigger",
        "note_runs": "Representative runs: rolling {rolling}, blue-green {bluegreen}, canary {canary}.",
        "note_meaning": "The step height is allocated pods divided by each arm's normal serving capacity.",
        "note_warm": "Blue-green's flat 2.00× line is warm duplication, not a measurement artifact.",
        "mobile_note": "Step height is allocated pods divided by normal serving capacity. Blue-green stays warm for the whole window.",
    },
    "es": {
        "title": "Capacidad asignada durante las mismas corridas",
        "mobile_title": "Capacidad durante las mismas corridas",
        "subtitle": "Pods totales normalizados contra la capacidad de servicio · muestras crudas de pods · mismas corridas medianas representativas",
        "mobile_subtitle": "Pods vs capacidad de servicio · muestras crudas · mismas corridas medianas",
        "detection": "detección",
        "zero": "cero v2",
        "run": "corrida {run}",
        "peak": "pico {peak}×",
        "mean": "media 15s {mean}×",
        "baseline_axis": "× capacidad de servicio",
        "seconds": "segundos desde el disparo",
        "note_runs": "Corridas representativas: rolling {rolling}, blue-green {bluegreen}, canary {canary}.",
        "note_meaning": "La altura del escalón es la cantidad de pods asignados dividida por la capacidad de servicio normal de cada brazo.",
        "note_warm": "La línea plana 2,00× de blue-green es duplicación warm, no un artefacto de medición.",
        "mobile_note": "El escalón muestra pods asignados divididos por la capacidad de servicio normal. Blue-green se mantiene warm durante toda la ventana.",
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


def fmt_fixed(value, lang="en"):
    rendered = f"{value:.2f}"
    return rendered.replace(".", ",") if lang == "es" else rendered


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


def representative_runs(payload):
    selected = {}
    for arm in ARMS:
        rows = [row for row in payload["runs"] if row["arm"] == arm]
        median_zero = statistics.median(row["trigger_to_last_v2_s"] for row in rows)
        selected[arm] = min(rows, key=lambda row: abs(row["trigger_to_last_v2_s"] - median_zero))
    return selected


def parse_response_row(line):
    parts = line.strip().split(",")
    if len(parts) < 4 or parts[0].startswith("#"):
        return None
    try:
        return {
            "t": float(parts[0]),
            "status": int(parts[1]),
            "version": parts[2],
        }
    except ValueError:
        return None


def traffic_buckets(run_row, raw_dir, seconds=15):
    log_path = raw_dir / f"deployment-strategies-measurements-{run_row['arm']}-run-{run_row['run']}.log"
    buckets = [
        {"total": 0, "stable": 0, "v2_ok": 0, "v2_err": 0}
        for _ in range(seconds)
    ]
    trigger = run_row["trigger_time"]
    for line in log_path.read_text(encoding="utf-8").splitlines():
        row = parse_response_row(line)
        if row is None:
            continue
        offset = row["t"] - trigger
        if offset < 0 or offset >= seconds:
            continue
        bucket = buckets[math.floor(offset)]
        bucket["total"] += 1
        if row["version"] == "v2":
            if row["status"] >= 500 or row["status"] == 0:
                bucket["v2_err"] += 1
            else:
                bucket["v2_ok"] += 1
        else:
            bucket["stable"] += 1
    return buckets


def capacity_samples(run_row, raw_dir):
    pod_path = raw_dir / f"deployment-strategies-measurements-{run_row['arm']}-run-{run_row['run']}-pods.json"
    trigger = run_row["trigger_time"]
    samples = []
    for sample in json.loads(pod_path.read_text(encoding="utf-8")):
        samples.append({
            "offset": sample["t"] - trigger,
            "total": sample["total"],
            "ready": sample["ready"],
            "ratio": sample["total"] / SERVING_REPLICAS[run_row["arm"]],
        })
    return sorted(samples, key=lambda sample: sample["offset"])


def capacity_series(samples, seconds=15):
    if not samples:
        return [(0.0, 0.0), (float(seconds), 0.0)]
    before_zero = [sample for sample in samples if sample["offset"] <= 0]
    initial = before_zero[-1] if before_zero else samples[0]
    current = initial["ratio"]
    series = [(0.0, current)]
    for sample in samples:
        offset = sample["offset"]
        ratio = sample["ratio"]
        if offset <= 0 or offset >= seconds:
            continue
        if abs(ratio - current) > 1e-9:
            series.append((offset, ratio))
            current = ratio
    series.append((float(seconds), current))
    return series


def capacity_stats(series, seconds=15):
    area = 0.0
    for index, (offset, ratio) in enumerate(series[:-1]):
        next_offset = series[index + 1][0]
        area += (next_offset - offset) * ratio
    return {
        "peak": max(ratio for _, ratio in series),
        "mean": area / seconds,
    }


def capacity_step_paths(series, plot_x, plot_y, plot_w, plot_h, seconds=15, max_y=2.25):
    def point(offset, ratio):
        x = plot_x + (offset / seconds) * plot_w
        y = plot_y + plot_h - (ratio / max_y) * plot_h
        return x, y

    start_x, start_y = point(*series[0])
    line = f"M{start_x:.2f} {start_y:.2f}"
    current_y = start_y
    for offset, ratio in series[1:-1]:
        transition_x, next_y = point(offset, ratio)
        line += f" L{transition_x:.2f} {current_y:.2f} L{transition_x:.2f} {next_y:.2f}"
        current_y = next_y
    end_x, _ = point(seconds, series[-1][1])
    line += f" L{end_x:.2f} {current_y:.2f}"
    baseline_y = plot_y + plot_h
    fill = f"{line} L{end_x:.2f} {baseline_y:.2f} L{start_x:.2f} {baseline_y:.2f} Z"
    return line, fill


def capacity_run_meta(c, row, stats, lang):
    peak = fmt_fixed(stats["peak"], lang)
    mean = fmt_fixed(stats["mean"], lang)
    return (
        f"{c['run'].format(run=row['run'])} · "
        f"{c['peak'].format(peak=peak)} · "
        f"{c['mean'].format(mean=mean)}"
    )


def capacity_panel(c, row, series, stats, arm_label, plot_x, plot_y, plot_w, plot_h, label_x, meta_x, title_y, lang, mobile=False):
    color = COLORS[row["arm"]]
    max_seconds = 15
    max_y = 2.25
    body = text(label_x, title_y, arm_label, 12 if mobile else 13, COLORS["heading"], weight=700)
    meta_y = title_y + 17 if mobile else title_y
    body += text(meta_x, meta_y, capacity_run_meta(c, row, stats, lang), 9 if mobile else 10, COLORS["muted"])
    scale_x = plot_w / max_seconds
    scale_y = plot_h / max_y
    for tick in (0, 1, 2):
        y = plot_y + plot_h - tick * scale_y
        body += f'<line x1="{plot_x}" y1="{y:.2f}" x2="{plot_x + plot_w}" y2="{y:.2f}" stroke="{COLORS["grid"]}" stroke-width="1"/>'
        body += text(plot_x - 7, y + 3, f"{tick}×", 8 if mobile else 9, COLORS["muted"], anchor="end")
    for tick in range(0, max_seconds + 1, 5):
        x = plot_x + tick * scale_x
        body += f'<line x1="{x:.2f}" y1="{plot_y}" x2="{x:.2f}" y2="{plot_y + plot_h}" stroke="{COLORS["grid"]}" stroke-width="1"/>'
    line, fill = capacity_step_paths(series, plot_x, plot_y, plot_w, plot_h, max_seconds, max_y)
    body += f'<path d="{fill}" fill="{color}" fill-opacity="0.14"/>'
    body += f'<path d="{line}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linejoin="round"/>'
    detection_x = plot_x + row["trigger_to_detection_s"] * scale_x
    zero_x = plot_x + row["trigger_to_last_v2_s"] * scale_x
    body += f'<line x1="{detection_x:.2f}" y1="{plot_y - 4}" x2="{detection_x:.2f}" y2="{plot_y + plot_h + 4}" stroke="#7c3aed" stroke-width="2" stroke-dasharray="3 2"/>'
    body += f'<line x1="{zero_x:.2f}" y1="{plot_y - 4}" x2="{zero_x:.2f}" y2="{plot_y + plot_h + 4}" stroke="{COLORS["heading"]}" stroke-width="2"/>'
    body += f'<rect x="{plot_x}" y="{plot_y}" width="{plot_w}" height="{plot_h}" fill="none" stroke="{COLORS["grid"]}"/>'
    return body


def render_capacity_desktop(payload, lang):
    c = CAPACITY_COPY[lang]
    width, height = 980, 540
    selected = representative_runs(payload)
    raw_dir = ROOT / "results" / "raw"
    samples = {arm: capacity_samples(row, raw_dir) for arm, row in selected.items()}
    series = {arm: capacity_series(values) for arm, values in samples.items()}
    stats = {arm: capacity_stats(values) for arm, values in series.items()}
    plot_x, plot_w, plot_h = 92, 820, 56
    starts = [124, 238, 352]

    body = text(24, 34, c["title"], 21, COLORS["heading"], weight=700)
    body += text(24, 57, c["subtitle"], 11, COLORS["muted"])
    body += marker_legend(c, 24, 88)
    body += text(plot_x + plot_w, starts[0] + 14, c["baseline_axis"], 9, COLORS["muted"], anchor="end")

    for index, arm in enumerate(ARMS):
        row = selected[arm]
        title_y = starts[index]
        plot_y = title_y + 22
        body += capacity_panel(
            c,
            row,
            series[arm],
            stats[arm],
            COPY[lang]["labels"][arm],
            plot_x,
            plot_y,
            plot_w,
            plot_h,
            24,
            176,
            title_y,
            lang,
        )

    axis_y = starts[-1] + 22 + plot_h + 18
    for tick in range(0, 16, 5):
        x = plot_x + tick * (plot_w / 15)
        body += text(x, axis_y, tick, 9, COLORS["muted"], anchor="middle")
    body += text(plot_x + plot_w, axis_y + 20, c["seconds"], 9, COLORS["muted"], anchor="end")
    body += text(24, 492, c["note_runs"].format(
        rolling=selected["rolling"]["run"],
        bluegreen=selected["bluegreen"]["run"],
        canary=selected["canary"]["run"],
    ), 10, COLORS["muted"])
    body += text(24, 510, c["note_meaning"], 10, COLORS["muted"])
    body += text(24, 528, c["note_warm"], 10, COLORS["muted"])
    return svg(width, height, c["title"], body)


def render_capacity_mobile(payload, lang):
    c = CAPACITY_COPY[lang]
    width, height = 420, 660
    selected = representative_runs(payload)
    raw_dir = ROOT / "results" / "raw"
    samples = {arm: capacity_samples(row, raw_dir) for arm, row in selected.items()}
    series = {arm: capacity_series(values) for arm, values in samples.items()}
    stats = {arm: capacity_stats(values) for arm, values in series.items()}
    plot_x, plot_w, plot_h = 42, 348, 58
    starts = [128, 298, 468]

    body = text(18, 30, c["mobile_title"], 18, COLORS["heading"], weight=700)
    subtitle_parts = [part.strip() for part in c["mobile_subtitle"].split("·")]
    if len(subtitle_parts) > 1:
        body += text(18, 50, " · ".join(subtitle_parts[:2]), 9, COLORS["muted"])
        body += text(18, 65, " · ".join(subtitle_parts[2:]), 9, COLORS["muted"])
    else:
        body += text(18, 50, c["mobile_subtitle"], 9, COLORS["muted"])
    body += marker_legend(c, 18, 94, mobile=True)

    for index, arm in enumerate(ARMS):
        row = selected[arm]
        title_y = starts[index]
        plot_y = title_y + 34
        body += capacity_panel(
            c,
            row,
            series[arm],
            stats[arm],
            COPY[lang]["labels"][arm],
            plot_x,
            plot_y,
            plot_w,
            plot_h,
            18,
            18,
            title_y,
            lang,
            mobile=True,
        )

    axis_y = starts[-1] + 34 + plot_h + 18
    for tick in range(0, 16, 5):
        x = plot_x + tick * (plot_w / 15)
        body += text(x, axis_y, tick, 8, COLORS["muted"], anchor="middle")
    body += text(plot_x + plot_w, axis_y + 18, c["seconds"], 8, COLORS["muted"], anchor="end")
    note_parts = c["mobile_note"].split(". ", 1)
    body += text(18, 614, note_parts[0] + ".", 9, COLORS["muted"])
    if len(note_parts) > 1:
        body += text(18, 629, note_parts[1], 9, COLORS["muted"])
    body += text(18, 648, c["note_runs"].format(
        rolling=selected["rolling"]["run"],
        bluegreen=selected["bluegreen"]["run"],
        canary=selected["canary"]["run"],
    ), 9, COLORS["muted"])
    return svg(width, height, c["mobile_title"], body)


def render_capacity(payload, lang="en", mobile=False):
    return render_capacity_mobile(payload, lang) if mobile else render_capacity_desktop(payload, lang)


def traffic_run_meta(c, row, lang):
    zero = fmt(row["trigger_to_last_v2_s"], "s", lang)
    return (
        f"{c['run'].format(run=row['run'])} · "
        f"{c['errors'].format(errors=row['v2_error_requests'])} · "
        f"{c['zero']} {zero}"
    )


def traffic_legend(c, x, y, mobile=False):
    stable_label = c["mobile_stable"] if mobile else c["stable"]
    ok_label = c["mobile_v2ok"] if mobile else c["v2ok"]
    err_label = c["mobile_v2err"] if mobile else c["v2err"]
    size = 9 if mobile else 10
    body = f'<rect x="{x}" y="{y - 9}" width="10" height="10" fill="#cbd5e1"/>'
    body += text(x + 15, y, stable_label, size, COLORS["muted"])
    ok_x = x + (112 if mobile else 170)
    body += f'<rect x="{ok_x}" y="{y - 9}" width="4" height="10" fill="{COLORS["rolling"]}"/>'
    body += f'<rect x="{ok_x + 4}" y="{y - 9}" width="4" height="10" fill="{COLORS["bluegreen"]}"/>'
    body += f'<rect x="{ok_x + 8}" y="{y - 9}" width="4" height="10" fill="{COLORS["canary"]}"/>'
    body += text(ok_x + 17, y, ok_label, size, COLORS["muted"])
    err_x = x + (272 if mobile else 405)
    body += f'<rect x="{err_x}" y="{y - 9}" width="10" height="10" fill="#dc2626"/>'
    body += text(err_x + 15, y, err_label, size, COLORS["muted"])
    return body


def marker_legend(c, x, y, mobile=False):
    size = 9 if mobile else 10
    body = f'<line x1="{x}" y1="{y - 9}" x2="{x}" y2="{y + 2}" stroke="#7c3aed" stroke-width="2" stroke-dasharray="3 2"/>'
    body += text(x + 7, y, c["detection"], size, COLORS["muted"])
    zero_x = x + (92 if mobile else 105)
    body += f'<line x1="{zero_x}" y1="{y - 9}" x2="{zero_x}" y2="{y + 2}" stroke="{COLORS["heading"]}" stroke-width="2"/>'
    body += text(zero_x + 7, y, c["zero"], size, COLORS["muted"])
    return body


def traffic_bars(buckets, plot_x, plot_y, plot_w, plot_h, color, max_seconds=15, max_y=30):
    body = ""
    scale_y = plot_h / max_y
    slot = plot_w / max_seconds
    for second, bucket in enumerate(buckets):
        bar_w = max(3, slot - 5)
        x = plot_x + second * slot + 2
        bottom = plot_y + plot_h
        stable_h = bucket["stable"] * scale_y
        ok_h = bucket["v2_ok"] * scale_y
        err_h = bucket["v2_err"] * scale_y
        if stable_h:
            body += f'<rect x="{x:.2f}" y="{bottom - stable_h:.2f}" width="{bar_w:.2f}" height="{stable_h:.2f}" fill="#cbd5e1"/>'
        if ok_h:
            body += f'<rect x="{x:.2f}" y="{bottom - stable_h - ok_h:.2f}" width="{bar_w:.2f}" height="{ok_h:.2f}" fill="{color}"/>'
        if err_h:
            body += f'<rect x="{x:.2f}" y="{bottom - stable_h - ok_h - err_h:.2f}" width="{bar_w:.2f}" height="{err_h:.2f}" fill="#dc2626"/>'
    return body


def traffic_panel(c, row, buckets, arm_label, plot_x, plot_y, plot_w, plot_h, label_x, meta_x, title_y, lang, mobile=False):
    color = COLORS[row["arm"]]
    max_seconds = len(buckets)
    body = text(label_x, title_y, arm_label, 12 if mobile else 13, COLORS["heading"], weight=700)
    meta_y = title_y + 17 if mobile else title_y
    body += text(meta_x, meta_y, traffic_run_meta(c, row, lang), 9 if mobile else 10, COLORS["muted"])
    scale_x = plot_w / max_seconds
    scale_y = plot_h / 30
    for tick in (0, 15, 30):
        y = plot_y + plot_h - tick * scale_y
        body += f'<line x1="{plot_x}" y1="{y:.2f}" x2="{plot_x + plot_w}" y2="{y:.2f}" stroke="{COLORS["grid"]}" stroke-width="1"/>'
        body += text(plot_x - 7, y + 3, tick, 8 if mobile else 9, COLORS["muted"], anchor="end")
    for tick in range(0, max_seconds + 1, 5):
        x = plot_x + tick * scale_x
        body += f'<line x1="{x:.2f}" y1="{plot_y}" x2="{x:.2f}" y2="{plot_y + plot_h}" stroke="{COLORS["grid"]}" stroke-width="1"/>'
    body += traffic_bars(buckets, plot_x, plot_y, plot_w, plot_h, color, max_seconds)
    detection_x = plot_x + row["trigger_to_detection_s"] * scale_x
    zero_x = plot_x + row["trigger_to_last_v2_s"] * scale_x
    body += f'<line x1="{detection_x:.2f}" y1="{plot_y - 4}" x2="{detection_x:.2f}" y2="{plot_y + plot_h + 4}" stroke="#7c3aed" stroke-width="2" stroke-dasharray="3 2"/>'
    body += f'<line x1="{zero_x:.2f}" y1="{plot_y - 4}" x2="{zero_x:.2f}" y2="{plot_y + plot_h + 4}" stroke="{COLORS["heading"]}" stroke-width="2"/>'
    body += f'<rect x="{plot_x}" y="{plot_y}" width="{plot_w}" height="{plot_h}" fill="none" stroke="{COLORS["grid"]}"/>'
    return body


def render_traffic_desktop(payload, lang):
    c = TRAFFIC_COPY[lang]
    width, height = 980, 620
    selected = representative_runs(payload)
    raw_dir = ROOT / "results" / "raw"
    buckets = {arm: traffic_buckets(row, raw_dir) for arm, row in selected.items()}
    plot_x, plot_w, plot_h = 112, 800, 70
    starts = [124, 272, 420]

    body = text(24, 34, c["title"], 21, COLORS["heading"], weight=700)
    body += text(24, 57, c["subtitle"], 11, COLORS["muted"])
    body += traffic_legend(c, 24, 82)
    body += marker_legend(c, 24, 100)

    for index, arm in enumerate(ARMS):
        row = selected[arm]
        title_y = starts[index]
        plot_y = title_y + 22
        body += traffic_panel(
            c,
            row,
            buckets[arm],
            COPY[lang]["labels"][arm],
            plot_x,
            plot_y,
            plot_w,
            plot_h,
            24,
            176,
            title_y,
            lang,
        )

    axis_y = starts[-1] + 22 + plot_h + 18
    for tick in range(0, 16, 5):
        x = plot_x + tick * (plot_w / 15)
        body += text(x, axis_y, tick, 9, COLORS["muted"], anchor="middle")
    body += text(plot_x + plot_w, axis_y + 20, c["seconds"], 9, COLORS["muted"], anchor="end")
    body += text(plot_x + plot_w, starts[0] + 14, c["responses"], 9, COLORS["muted"], anchor="end")
    body += text(24, 584, c["note_runs"].format(
        rolling=selected["rolling"]["run"],
        bluegreen=selected["bluegreen"]["run"],
        canary=selected["canary"]["run"],
    ), 10, COLORS["muted"])
    body += text(24, 602, c["note_meaning"], 10, COLORS["muted"])
    return svg(width, height, c["title"], body)


def render_traffic_mobile(payload, lang):
    c = TRAFFIC_COPY[lang]
    width, height = 420, 750
    selected = representative_runs(payload)
    raw_dir = ROOT / "results" / "raw"
    buckets = {arm: traffic_buckets(row, raw_dir) for arm, row in selected.items()}
    plot_x, plot_w, plot_h = 54, 336, 72
    starts = [134, 320, 506]

    body = text(18, 30, c["mobile_title"], 18, COLORS["heading"], weight=700)
    subtitle_parts = [part.strip() for part in c["mobile_subtitle"].split("·")]
    if len(subtitle_parts) > 1:
        body += text(18, 50, " · ".join(subtitle_parts[:2]), 9, COLORS["muted"])
        body += text(18, 65, " · ".join(subtitle_parts[2:]), 9, COLORS["muted"])
    else:
        body += text(18, 50, c["mobile_subtitle"], 9, COLORS["muted"])
    body += traffic_legend(c, 18, 90, mobile=True)
    body += marker_legend(c, 18, 108, mobile=True)

    for index, arm in enumerate(ARMS):
        row = selected[arm]
        title_y = starts[index]
        plot_y = title_y + 34
        body += traffic_panel(
            c,
            row,
            buckets[arm],
            COPY[lang]["labels"][arm],
            plot_x,
            plot_y,
            plot_w,
            plot_h,
            18,
            18,
            title_y,
            lang,
            mobile=True,
        )
    axis_y = starts[-1] + 34 + plot_h + 18
    for tick in range(0, 16, 5):
        x = plot_x + tick * (plot_w / 15)
        body += text(x, axis_y, tick, 8, COLORS["muted"], anchor="middle")
    body += text(plot_x + plot_w, axis_y + 18, c["seconds"], 8, COLORS["muted"], anchor="end")
    note_parts = c["mobile_note"].split(". ", 1)
    body += text(18, 690, note_parts[0] + ".", 9, COLORS["muted"])
    if len(note_parts) > 1:
        body += text(18, 705, note_parts[1], 9, COLORS["muted"])
    body += text(18, 728, c["note_runs"].format(
        rolling=selected["rolling"]["run"],
        bluegreen=selected["bluegreen"]["run"],
        canary=selected["canary"]["run"],
    ), 9, COLORS["muted"])
    return svg(width, height, c["mobile_title"], body)


def render_traffic(payload, lang="en", mobile=False):
    return render_traffic_mobile(payload, lang) if mobile else render_traffic_desktop(payload, lang)


def render_capacity(payload, lang="en", mobile=False):
    return render_capacity_mobile(payload, lang) if mobile else render_capacity_desktop(payload, lang)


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
            traffic_path = output_dir / f"deployment-traffic-timeline-{lang}-{suffix}.svg"
            traffic_path.write_text(render_traffic(payload, lang, mobile), encoding="utf-8")
            print(traffic_path)
            capacity_path = output_dir / f"deployment-capacity-timeline-{lang}-{suffix}.svg"
            capacity_path.write_text(render_capacity(payload, lang, mobile), encoding="utf-8")
            print(capacity_path)


if __name__ == "__main__":
    main()
