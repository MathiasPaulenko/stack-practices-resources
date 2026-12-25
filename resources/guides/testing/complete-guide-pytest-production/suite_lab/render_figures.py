"""Render localized SVG charts from the measured pytest benchmark data."""
from __future__ import annotations

import argparse
import html
import json
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d0d5dd"
FONT = "Inter,Arial,sans-serif"
MONO = "Consolas,Menlo,monospace"
COLORS = {
    "unit": "#175cd3",
    "io": "#12b76a",
    "setup-heavy": "#f79009",
}
CONFIG_LABELS = {
    "serial": "serial",
    "n2-load": "-n 2 load",
    "n4-load": "-n 4 load",
    "n4-loadscope": "-n 4 loadscope",
    "n4-loadfile": "-n 4 loadfile",
}
CONFIGS = ["serial", "n2-load", "n4-load", "n4-loadscope", "n4-loadfile"]
COVERAGE_MODES = ["off", "line", "branch", "sysmon-branch", "xdist-off", "xdist-line", "xdist-branch"]
SHAPES = ["unit", "io", "setup-heavy"]

STRINGS = {
    "en": {
        "runtime_title": "Parallelism pays only when the suite has enough work",
        "runtime_title_mobile": ["Parallelism pays only when", "the suite has enough work"],
        "runtime_sub": "Median wall time by suite shape and xdist mode · {date}",
        "coverage_title": "Coverage changes the runtime budget",
        "coverage_title_mobile": ["Coverage changes", "the runtime budget"],
        "coverage_sub": "Median wall time for unit and I/O-shaped suites · {date}",
        "schedule_title": "Scheduling decides whether workers finish together",
        "schedule_title_mobile": ["Scheduling decides whether workers", "finish together"],
        "schedule_sub": "Test execution windows by worker for the I/O-shaped suite · {date}",
        "seconds": "seconds",
        "speedup": "speedup",
        "source": "Source: benchmark-summary.json + timing-events.jsonl · measured {date}",
        "coverage_source": "Source: coverage-summary.json · measured {date}",
        "spread_title": "The direction repeats across all five runs",
        "spread_title_mobile": ["The direction repeats", "across all five runs"],
        "spread_sub": "Wall time normalized to each shape's serial median · {date}",
        "spread_note": "dot = one subprocess run · tick = median · lower is better",
        "spread_source": "Source: benchmark-runs.jsonl · measured {date}",
        "validation_title": "A second timer confirms direction, not ranking",
        "validation_title_mobile": ["A second timer confirms direction,", "not ranking"],
        "validation_sub": "Primary harness versus hyperfine speedups · {date}",
        "validation_source": "Source: benchmark-summary.json + hyperfine-scaling.json · measured {date}",
        "coverage_spread_title": "Branch and sysmon overlap; xdist dominates the cost",
        "coverage_spread_title_mobile": ["Branch and sysmon overlap;", "xdist dominates the cost"],
        "coverage_spread_sub": "Wall time normalized to each shape's no-coverage serial median · {date}",
        "coverage_spread_source": "Source: coverage-runs.jsonl · measured {date}",
        "primary": "primary harness",
        "hyperfine": "hyperfine",
        "speedup_vs_serial": "speedup vs serial",
        "comparison_labels": {
            "unit-n4": "unit · -n 4 load",
            "io-load": "I/O · load",
            "io-loadscope": "I/O · loadscope",
            "setup-n4": "setup-heavy · -n 4 load",
        },
        "load": "load",
        "loadscope": "loadscope",
        "worker": "worker",
        "no_events": "no timing events",
        "shape_labels": {"unit": "pure unit", "io": "I/O shaped", "setup-heavy": "costly session setup"},
    },
    "es": {
        "runtime_title": "El paralelismo paga solo cuando la suite tiene suficiente trabajo",
        "runtime_title_mobile": ["El paralelismo paga solo cuando", "la suite tiene suficiente trabajo"],
        "runtime_sub": "Tiempo mediano por forma de suite y modo xdist · {date}",
        "coverage_title": "La cobertura cambia el presupuesto de runtime",
        "coverage_title_mobile": ["La cobertura cambia", "el presupuesto de runtime"],
        "coverage_sub": "Tiempo mediano de las suites unitarias y con E/S · {date}",
        "schedule_title": "La distribución decide si los workers terminan juntos",
        "schedule_title_mobile": ["La distribución decide si los workers", "terminan juntos"],
        "schedule_sub": "Ventanas de ejecución por worker en la suite con forma de E/S · {date}",
        "seconds": "segundos",
        "speedup": "aceleración",
        "source": "Fuente: benchmark-summary.json + timing-events.jsonl · medido el {date}",
        "coverage_source": "Fuente: coverage-summary.json · medido el {date}",
        "spread_title": "La dirección se repite en las cinco ejecuciones",
        "spread_title_mobile": ["La dirección se repite", "en las cinco ejecuciones"],
        "spread_sub": "Tiempo normalizado a la mediana serial de cada forma · {date}",
        "spread_note": "punto = un subproceso · marca = mediana · menos es mejor",
        "spread_source": "Fuente: benchmark-runs.jsonl · medido el {date}",
        "validation_title": "Un segundo cronómetro confirma la dirección, no el ranking",
        "validation_title_mobile": ["Un segundo cronómetro confirma", "la dirección, no el ranking"],
        "validation_sub": "Aceleración del harness principal frente a hyperfine · {date}",
        "validation_source": "Fuente: benchmark-summary.json + hyperfine-scaling.json · medido el {date}",
        "coverage_spread_title": "Branch y sysmon se solapan; xdist domina el coste",
        "coverage_spread_title_mobile": ["Branch y sysmon se solapan;", "xdist domina el coste"],
        "coverage_spread_sub": "Tiempo normalizado a la mediana serial sin cobertura de cada forma · {date}",
        "coverage_spread_source": "Fuente: coverage-runs.jsonl · medido el {date}",
        "primary": "harness principal",
        "hyperfine": "hyperfine",
        "speedup_vs_serial": "aceleración vs serial",
        "comparison_labels": {
            "unit-n4": "unitaria · -n 4 load",
            "io-load": "E/S · load",
            "io-loadscope": "E/S · loadscope",
            "setup-n4": "setup costoso · -n 4 load",
        },
        "load": "load",
        "loadscope": "loadscope",
        "worker": "worker",
        "no_events": "sin eventos de tiempo",
        "shape_labels": {"unit": "unitaria pura", "io": "con E/S", "setup-heavy": "setup de sesión costoso"},
    },
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def text(x: float, y: float, value: object, size: int, fill: str = INK, weight: int = 400,
         family: str = FONT, anchor: str = "start") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" fill="{fill}" '
        f'font-weight="{weight}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def rect(x: float, y: float, w: float, h: float, fill: str, stroke: str = "none", radius: float = 0,
         opacity: float = 1.0) -> str:
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0.1):.1f}" height="{h:.1f}" rx="{radius}" '
        f'fill="{fill}" stroke="{stroke}" opacity="{opacity}"/>'
    )


def line(x1: float, y1: float, x2: float, y2: float, stroke: str = GRID, width: float = 1) -> str:
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{width}"/>'


def circle(cx: float, cy: float, radius: float, fill: str, opacity: float = 1.0) -> str:
    return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius:.1f}" fill="{fill}" opacity="{opacity}"/>'


def svg_doc(width: int, height: int, title: str, aria: str, body: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(aria)}">'
        f'<title>{esc(title)}</title>' + "".join(body) + "</svg>"
    )


def add_chart_header(body: list[str], s: dict[str, Any], key: str, subtitle: str, mobile: bool) -> None:
    title = s[key]
    if mobile:
        lines = s.get(f"{key}_mobile", [title])
        y = 30
        for line_value in lines:
            body.append(text(28, y, line_value, 18, weight=700))
            y += 20
        body.append(text(28, y + 4, subtitle, 11, fill=MUTED))
    else:
        body.append(text(28, 38, title, 22, weight=700))
        body.append(text(28, 61, subtitle, 12, fill=MUTED))


def load_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def methodology_date(data_dir: Path) -> str:
    return str(load_json(data_dir / "methodology.json").get("measuredAt", "unknown"))


def format_number(value: float, locale: str, digits: int = 2, strip_zeros: bool = True) -> str:
    formatted = f"{value:.{digits}f}"
    if strip_zeros:
        formatted = formatted.rstrip("0").rstrip(".")
    return formatted.replace(".", ",") if locale == "es" else formatted


def format_seconds(value: float, locale: str) -> str:
    return format_number(value, locale)


def format_factor(value: float, locale: str) -> str:
    return format_number(value, locale, strip_zeros=False)


def runtime_rows(data_dir: Path) -> dict[tuple[str, str], dict[str, Any]]:
    rows = load_json(data_dir / "benchmark-summary.json")["rows"]
    return {(row["shape"], row["configuration"]): row for row in rows}


def render_runtime_scaling(data_dir: Path, locale: str, mobile: bool) -> str:
    s = STRINGS[locale]
    measured = methodology_date(data_dir)
    rows = runtime_rows(data_dir)
    width, height = (430, 760) if mobile else (1120, 430)
    body: list[str] = [rect(0, 0, width, height, "#ffffff")]
    add_chart_header(body, s, "runtime_title", s["runtime_sub"].format(date=measured), mobile)

    max_seconds = max((row["median_seconds"] for row in rows.values()), default=1.0)
    if mobile:
        panel_top = 104
        for panel_index, shape in enumerate(SHAPES):
            top = panel_top + panel_index * 205
            left = 30
            chart_w = 360
            chart_h = 118
            body.append(text(left, top, s["shape_labels"][shape], 15, weight=700))
            body.append(text(width - 28, top, s["seconds"], 11, fill=MUTED, anchor="end"))
            for tick in range(4):
                value = max_seconds * tick / 3
                y = top + 18 + chart_h - (value / max_seconds) * chart_h
                body.append(line(left + 38, y, left + 38 + chart_w - 55, y))
                body.append(text(left + 32, y + 4, format_seconds(value, locale), 10, fill=MUTED, anchor="end"))
            bar_w = 42
            for config_index, config in enumerate(CONFIGS):
                row = rows.get((shape, config))
                if not row:
                    continue
                x = left + 48 + config_index * 62
                bar_h = (row["median_seconds"] / max_seconds) * chart_h
                y = top + 18 + chart_h - bar_h
                body.append(rect(x, y, bar_w, bar_h, COLORS[shape], radius=3))
                body.append(text(x + bar_w / 2, y - 5, f"{format_factor(row['speedup_vs_serial'], locale)}×", 10, anchor="middle", family=MONO))
                label = CONFIG_LABELS[config].replace("-n ", "n")
                body.append(text(x + bar_w / 2, top + 18 + chart_h + 17, label, 10, fill=MUTED, anchor="middle"))
    else:
        left, top = 68, 94
        chart_w, chart_h = 990, 250
        for tick in range(5):
            value = max_seconds * tick / 4
            y = top + chart_h - (value / max_seconds) * chart_h
            body.append(line(left, y, left + chart_w, y))
            body.append(text(left - 10, y + 4, format_seconds(value, locale), 12, fill=MUTED, anchor="end"))
        body.append(text(24, top + chart_h / 2, s["seconds"], 12, fill=MUTED))
        group_w = chart_w / len(CONFIGS)
        bar_w = 42
        for config_index, config in enumerate(CONFIGS):
            group_x = left + config_index * group_w
            for shape_index, shape in enumerate(SHAPES):
                row = rows.get((shape, config))
                if not row:
                    continue
                x = group_x + 28 + shape_index * (bar_w + 8)
                bar_h = (row["median_seconds"] / max_seconds) * chart_h
                y = top + chart_h - bar_h
                body.append(rect(x, y, bar_w, bar_h, COLORS[shape], radius=3))
                body.append(text(x + bar_w / 2, y - 6, f"{format_factor(row['speedup_vs_serial'], locale)}×", 11, anchor="middle", family=MONO))
            body.append(text(group_x + group_w / 2, top + chart_h + 24, CONFIG_LABELS[config], 12, fill=MUTED, anchor="middle"))
        legend_x = 860
        for index, shape in enumerate(SHAPES):
            y = 34 + index * 18
            body.append(rect(legend_x, y - 10, 10, 10, COLORS[shape], radius=2))
            body.append(text(legend_x + 16, y, s["shape_labels"][shape], 12, fill=MUTED))

    body.append(text(28, height - 18, s["source"].format(date=measured), 11, fill=MUTED))
    title = s["runtime_title"]
    return svg_doc(width, height, title, title, body)



def short_mode_label(mode: str) -> str:
    return {
        "off": "off",
        "line": "line",
        "branch": "branch",
        "sysmon-branch": "sysmon",
        "xdist-off": "x-off",
        "xdist-line": "x-line",
        "xdist-branch": "x-branch",
    }.get(mode, mode)

def render_coverage_cost(data_dir: Path, locale: str, mobile: bool) -> str:
    s = STRINGS[locale]
    measured = methodology_date(data_dir)
    rows = load_json(data_dir / "coverage-summary.json")["rows"]
    width, height = (430, 720) if mobile else (1120, 430)
    body: list[str] = [rect(0, 0, width, height, "#ffffff")]
    add_chart_header(body, s, "coverage_title", s["coverage_sub"].format(date=measured), mobile)
    max_seconds = max((row["median_seconds"] for row in rows), default=1.0)
    modes = []
    for row in rows:
        if row["mode"] not in modes:
            modes.append(row["mode"])
    shapes = [shape for shape in ("unit", "io") if any(row.get("shape", "io") == shape for row in rows)]
    row_map = {(row.get("shape", "io"), row["mode"]): row for row in rows}

    if mobile:
        panel_tops = {"unit": 110, "io": 400}
        for shape in shapes:
            top = panel_tops.get(shape, 100)
            left = 34
            chart_w = 330
            chart_h = 160
            body.append(text(left, top - 12, s["shape_labels"][shape], 15, weight=700))
            for tick in range(4):
                value = max_seconds * tick / 3
                y = top + chart_h - (value / max_seconds) * chart_h
                body.append(line(left + 38, y, left + 38 + chart_w, y))
                body.append(text(left + 32, y + 4, format_seconds(value, locale), 10, fill=MUTED, anchor="end"))
            group_w = chart_w / max(len(modes), 1)
            for index, mode in enumerate(modes):
                row = row_map.get((shape, mode))
                if not row:
                    continue
                x = left + 44 + index * group_w + group_w / 2 - 18
                bar_h = (row["median_seconds"] / max_seconds) * chart_h
                y = top + chart_h - bar_h
                body.append(rect(x, y, 36, bar_h, COLORS[shape], radius=4))
                body.append(text(x + 18, y - 6, f"{format_factor(row.get('cost_vs_off', 1), locale)}×", 10, anchor="middle", family=MONO, weight=700))
                body.append(text(x + 18, top + chart_h + 16, short_mode_label(mode), 10, fill=MUTED, anchor="middle"))
    else:
        left, top = 78, 104
        chart_w, chart_h = 950, 230
        for tick in range(5):
            value = max_seconds * tick / 4
            y = top + chart_h - (value / max_seconds) * chart_h
            body.append(line(left, y, left + chart_w, y))
            body.append(text(left - 10, y + 4, format_seconds(value, locale), 12, fill=MUTED, anchor="end"))
        group_w = chart_w / max(len(modes), 1)
        bar_w = 48
        for mode_index, mode in enumerate(modes):
            group_x = left + mode_index * group_w
            for shape_index, shape in enumerate(shapes):
                row = row_map.get((shape, mode))
                if not row:
                    continue
                x = group_x + group_w / 2 - len(shapes) * (bar_w + 8) / 2 + shape_index * (bar_w + 8)
                bar_h = (row["median_seconds"] / max_seconds) * chart_h
                y = top + chart_h - bar_h
                body.append(rect(x, y, bar_w, bar_h, COLORS[shape], radius=4))
                body.append(text(x + bar_w / 2, y - 7, f"{format_factor(row.get('cost_vs_off', 1), locale)}×", 11, anchor="middle", family=MONO, weight=700))
            body.append(text(group_x + group_w / 2, top + chart_h + 24, mode, 12, fill=MUTED, anchor="middle"))
        legend_x = 900
        for index, shape in enumerate(shapes):
            y = 36 + index * 18
            body.append(rect(legend_x, y - 10, 10, 10, COLORS[shape], radius=2))
            body.append(text(legend_x + 16, y, s["shape_labels"][shape], 12, fill=MUTED))

    body.append(text(28, height - 18, s["coverage_source"].format(date=measured), 11, fill=MUTED))
    title = s["coverage_title"]
    return svg_doc(width, height, title, title, body)


def draw_coverage_spread_panel(
    body: list[str],
    runs: list[dict[str, Any]],
    shape: str,
    x0: float,
    y0: float,
    width: float,
    height: float,
    locale: str,
    label_axis: bool,
) -> None:
    s = STRINGS[locale]
    shape_runs = [run for run in runs if run.get("shape") == shape and run.get("returncode") == 0]
    baseline_times = [float(run["wall_seconds"]) for run in shape_runs if run.get("mode") == "off"]
    if not baseline_times:
        return
    baseline = statistics.median(baseline_times)
    low, high = 0.4, 2.3
    body.append(text(x0, y0 - 12, s["shape_labels"][shape], 15, weight=700))
    chart_x = x0 + 18
    chart_w = width - 28
    for tick in (0.5, 1.0, 1.5, 2.0):
        y = spread_y(tick, y0, height, low, high)
        body.append(line(chart_x, y, chart_x + chart_w, y, stroke="#98a2b3" if tick == 1.0 else "#d0d5dd", width=2 if tick == 1.0 else 1))
        if label_axis:
            body.append(text(x0 - 4, y + 4, f"{format_number(tick, locale, 1, strip_zeros=False)}×", 10, fill=MUTED, anchor="end"))
    short_labels = {
        "off": "off",
        "line": "line",
        "branch": "branch",
        "sysmon-branch": "sysmon",
        "xdist-off": "x-off",
        "xdist-line": "x-line",
        "xdist-branch": "x-branch",
    }
    step = chart_w / len(COVERAGE_MODES)
    label_size = 9 if width < 400 else 10
    for mode_index, mode in enumerate(COVERAGE_MODES):
        values = [
            (int(run.get("repetition", 0)), float(run["wall_seconds"]) / baseline)
            for run in shape_runs
            if run.get("mode") == mode
        ]
        if not values:
            continue
        center = chart_x + step * (mode_index + 0.5)
        raw_values = [value for _rep, value in values]
        low_y = spread_y(min(raw_values), y0, height, low, high)
        high_y = spread_y(max(raw_values), y0, height, low, high)
        median_y = spread_y(statistics.median(raw_values), y0, height, low, high)
        body.append(line(center, high_y, center, low_y, stroke=COLORS[shape], width=1))
        body.append(line(center - 9, median_y, center + 9, median_y, stroke=INK, width=2))
        for repetition, value in values:
            jitter = ((repetition % 5) - 2) * 3.5
            body.append(circle(center + jitter, spread_y(value, y0, height, low, high), 3.0, COLORS[shape], opacity=0.74))
        body.append(text(center, y0 + height + 17, short_labels[mode], label_size, fill=MUTED, anchor="middle"))


def render_coverage_spread(data_dir: Path, locale: str, mobile: bool) -> str:
    s = STRINGS[locale]
    measured = methodology_date(data_dir)
    runs = load_jsonl(data_dir / "coverage-runs.jsonl")
    width, height = (430, 540) if mobile else (1120, 430)
    body: list[str] = [rect(0, 0, width, height, "#ffffff")]
    add_chart_header(body, s, "coverage_spread_title", s["coverage_spread_sub"].format(date=measured), mobile)
    body.append(text(28, 94 if mobile else 82, s["spread_note"], 11, fill=MUTED))
    if mobile:
        for index, shape in enumerate(("unit", "io")):
            draw_coverage_spread_panel(body, runs, shape, 48, 132 + index * 200, 350, 126, locale, index == 0)
    else:
        for index, shape in enumerate(("unit", "io")):
            draw_coverage_spread_panel(body, runs, shape, 72 + index * 510, 126, 460, 220, locale, index == 0)
    body.append(text(28, height - 18, s["coverage_spread_source"].format(date=measured), 11, fill=MUTED))
    title = s["coverage_spread_title"]
    return svg_doc(width, height, title, title, body)


def load_events(data_dir: Path) -> list[dict[str, Any]]:
    path = data_dir / "timing-events.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def pair_events(events: list[dict[str, Any]], shape: str, configuration: str) -> dict[str, list[tuple[float, float, str]]]:
    starts: dict[tuple[str, str], float] = {}
    segments: dict[str, list[tuple[float, float, str]]] = defaultdict(list)
    relevant = [event for event in events if event.get("shape") == shape and event.get("configuration") == configuration]
    for event in relevant:
        key = (event["worker"], event["nodeid"])
        if event["event"] == "start":
            starts[key] = float(event["epoch"])
        elif event["event"] == "finish" and key in starts:
            segments[event["worker"]].append((starts.pop(key), float(event["epoch"]), event["nodeid"]))
    for worker_segments in segments.values():
        worker_segments.sort()
    return segments


def draw_schedule_panel(body: list[str], segments: dict[str, list[tuple[float, float, str]]], x0: float, y0: float,
                        width: float, height: float, label: str, locale: str) -> None:
    s = STRINGS[locale]
    body.append(text(x0, y0 - 10, label, 14, weight=700))
    all_times = [value for worker_segments in segments.values() for segment in worker_segments for value in segment[:2]]
    if not all_times:
        body.append(text(x0 + width / 2, y0 + height / 2, s["no_events"], 12, fill=MUTED, anchor="middle"))
        return
    start = min(all_times)
    end = max(all_times)
    span = max(end - start, 0.001)
    workers = sorted(segments, key=lambda item: (item == "master", item))
    lane_h = min(28, (height - 34) / max(len(workers), 1))
    for index, worker in enumerate(workers):
        lane_y = y0 + 18 + index * (lane_h + 8)
        body.append(text(x0, lane_y + 14, worker, 11, fill=MUTED, family=MONO))
        bar_x0 = x0 + 48
        bar_w = width - 58
        body.append(rect(bar_x0, lane_y, bar_w, lane_h, "#f2f4f7", radius=4))
        for seg_start, seg_end, _nodeid in segments[worker]:
            x = bar_x0 + ((seg_start - start) / span) * bar_w
            w = ((seg_end - seg_start) / span) * bar_w
            body.append(rect(x, lane_y + 3, w, lane_h - 6, "#175cd3", radius=2, opacity=0.88))
    axis_y = y0 + height - 8
    body.append(line(x0 + 48, axis_y, x0 + width - 10, axis_y, stroke="#98a2b3"))
    for tick in range(3):
        value = span * tick / 2
        x = x0 + 48 + (width - 58) * tick / 2
        body.append(text(x, axis_y + 14, f"{format_number(value, locale, 1, strip_zeros=False)}s", 10, fill=MUTED, anchor="middle", family=MONO))


def spread_y(value: float, top: float, height: float, low: float = 0.4, high: float = 1.9) -> float:
    clamped = min(max(value, low), high)
    return top + height - ((clamped - low) / (high - low)) * height


def draw_spread_panel(
    body: list[str],
    runs: list[dict[str, Any]],
    shape: str,
    x0: float,
    y0: float,
    width: float,
    height: float,
    locale: str,
    label_axis: bool,
) -> None:
    s = STRINGS[locale]
    shape_runs = [run for run in runs if run.get("shape") == shape and run.get("returncode") == 0]
    serial_times = [float(run["wall_seconds"]) for run in shape_runs if run.get("configuration") == "serial"]
    if not serial_times:
        return
    serial_median = statistics.median(serial_times)
    body.append(text(x0, y0 - 12, s["shape_labels"][shape], 15, weight=700))
    chart_x = x0 + 18
    chart_w = width - 28
    for tick in (0.5, 1.0, 1.5):
        y = spread_y(tick, y0, height)
        body.append(line(chart_x, y, chart_x + chart_w, y, stroke="#d0d5dd", width=2 if tick == 1.0 else 1))
        if label_axis:
            body.append(text(x0 - 4, y + 4, f"{format_number(tick, locale, 1, strip_zeros=False)}×", 10, fill=MUTED, anchor="end"))
    short_labels = {"serial": "serial", "n2-load": "n2", "n4-load": "n4", "n4-loadscope": "scope", "n4-loadfile": "file"}
    step = chart_w / len(CONFIGS)
    for config_index, config in enumerate(CONFIGS):
        values = [
            (int(run.get("repetition", 0)), float(run["wall_seconds"]) / serial_median)
            for run in shape_runs
            if run.get("configuration") == config
        ]
        if not values:
            continue
        center = chart_x + step * (config_index + 0.5)
        raw_values = [value for _rep, value in values]
        low_y = spread_y(min(raw_values), y0, height)
        high_y = spread_y(max(raw_values), y0, height)
        median_y = spread_y(statistics.median(raw_values), y0, height)
        body.append(line(center, high_y, center, low_y, stroke=COLORS[shape], width=1))
        body.append(line(center - 10, median_y, center + 10, median_y, stroke=INK, width=2))
        for repetition, value in values:
            jitter = ((repetition % 5) - 2) * 4
            body.append(circle(center + jitter, spread_y(value, y0, height), 3.2, COLORS[shape], opacity=0.74))
        body.append(text(center, y0 + height + 17, short_labels[config], 10, fill=MUTED, anchor="middle"))


def render_benchmark_spread(data_dir: Path, locale: str, mobile: bool) -> str:
    s = STRINGS[locale]
    measured = methodology_date(data_dir)
    runs = load_jsonl(data_dir / "benchmark-runs.jsonl")
    width, height = (430, 720) if mobile else (1120, 470)
    body: list[str] = [rect(0, 0, width, height, "#ffffff")]
    add_chart_header(body, s, "spread_title", s["spread_sub"].format(date=measured), mobile)
    body.append(text(28, 94 if mobile else 82, s["spread_note"], 11, fill=MUTED))
    if mobile:
        for index, shape in enumerate(SHAPES):
            draw_spread_panel(body, runs, shape, 48, 132 + index * 200, 350, 118, locale, index == 0)
    else:
        for index, shape in enumerate(SHAPES):
            draw_spread_panel(body, runs, shape, 72 + index * 345, 128, 300, 225, locale, index == 0)
    body.append(text(28, height - 18, s["spread_source"].format(date=measured), 11, fill=MUTED))
    title = s["spread_title"]
    return svg_doc(width, height, title, title, body)


def render_worker_schedule(data_dir: Path, locale: str, mobile: bool) -> str:
    s = STRINGS[locale]
    measured = methodology_date(data_dir)
    events = load_events(data_dir)
    width, height = (430, 720) if mobile else (1120, 380)
    body: list[str] = [rect(0, 0, width, height, "#ffffff")]
    add_chart_header(body, s, "schedule_title", s["schedule_sub"].format(date=measured), mobile)
    if mobile:
        draw_schedule_panel(
            body,
            pair_events(events, "io", "n4-load"),
            24,
            106,
            382,
            250,
            s["load"],
            locale,
        )
        draw_schedule_panel(
            body,
            pair_events(events, "io", "n4-loadscope"),
            24,
            418,
            382,
            250,
            s["loadscope"],
            locale,
        )
    else:
        draw_schedule_panel(
            body,
            pair_events(events, "io", "n4-load"),
            42,
            110,
            500,
            210,
            s["load"],
            locale,
        )
        draw_schedule_panel(
            body,
            pair_events(events, "io", "n4-loadscope"),
            592,
            110,
            500,
            210,
            s["loadscope"],
            locale,
        )
    body.append(text(28, height - 18, s["source"].format(date=measured), 11, fill=MUTED))
    title = s["schedule_title"]
    return svg_doc(width, height, title, title, body)


VALIDATION_COMPARISONS = [
    ("unit-n4", "unit", "n4-load"),
    ("io-load", "io", "n4-load"),
    ("io-loadscope", "io", "n4-loadscope"),
    ("setup-n4", "setup-heavy", "n4-load"),
]


def hyperfine_speedups(data_dir: Path) -> dict[tuple[str, str], float]:
    path = data_dir / "hyperfine-scaling.json"
    if not path.exists():
        return {}
    results = load_json(path)["results"]
    medians: dict[tuple[str, str], float] = {}
    for result in results:
        command = result["command"]
        shape = next((candidate for candidate in SHAPES if f"generated/{candidate}" in command), None)
        if shape is None:
            continue
        if "--dist=loadscope" in command:
            configuration = "n4-loadscope"
        elif "--dist=load" in command:
            configuration = "n4-load"
        else:
            configuration = "serial"
        times = [float(item["time_wall_clock"]["value"]) for item in result["measurements"] if item.get("exit_code") == 0]
        if times:
            medians[(shape, configuration)] = statistics.median(times)
    speedups: dict[tuple[str, str], float] = {}
    for (shape, configuration), median in medians.items():
        serial = medians.get((shape, "serial"))
        if serial and configuration != "serial":
            speedups[(shape, configuration)] = serial / median
    return speedups


def validation_rows(data_dir: Path) -> list[dict[str, Any]]:
    primary_rows = runtime_rows(data_dir)
    hyperfine_rows = hyperfine_speedups(data_dir)
    rows: list[dict[str, Any]] = []
    for key, shape, configuration in VALIDATION_COMPARISONS:
        primary = primary_rows.get((shape, configuration), {}).get("speedup_vs_serial")
        independent = hyperfine_rows.get((shape, configuration))
        if primary is not None and independent is not None:
            rows.append({"key": key, "primary": float(primary), "hyperfine": float(independent)})
    return rows


def render_instrument_validation(data_dir: Path, locale: str, mobile: bool) -> str:
    s = STRINGS[locale]
    measured = methodology_date(data_dir)
    rows = validation_rows(data_dir)
    width, height = (430, 600) if mobile else (1120, 390)
    body: list[str] = [rect(0, 0, width, height, "#ffffff")]
    add_chart_header(body, s, "validation_title", s["validation_sub"].format(date=measured), mobile)

    max_speedup = 2.0
    if mobile:
        chart_left, chart_w = 150, 235
        top, row_h = 130, 92
        tick_values = (0.0, 1.0, 2.0)
        label_size = 10
    else:
        chart_left, chart_w = 285, 730
        top, row_h = 112, 56
        tick_values = (0.0, 0.5, 1.0, 1.5, 2.0)
        label_size = 12

    def x_for(value: float) -> float:
        return chart_left + (min(value, max_speedup) / max_speedup) * chart_w

    axis_end = top + row_h * len(rows) + 4
    for tick in tick_values:
        x = x_for(tick)
        body.append(line(x, top - 8, x, axis_end, stroke="#98a2b3" if tick == 1.0 else GRID, width=2 if tick == 1.0 else 1))
        body.append(text(x, axis_end + 18, f"{format_number(tick, locale, 1, strip_zeros=False)}×", 10, fill=MUTED, anchor="middle", family=MONO))

    legend_y = 38 if not mobile else 102
    legend_x = width - (250 if not mobile else 220)
    body.append(rect(legend_x, legend_y - 10, 10, 10, "#175cd3", radius=2))
    body.append(text(legend_x + 16, legend_y, s["primary"], 11, fill=MUTED))
    body.append(rect(legend_x + (118 if not mobile else 105), legend_y - 10, 10, 10, "#f79009", radius=2))
    body.append(text(legend_x + (134 if not mobile else 121), legend_y, s["hyperfine"], 11, fill=MUTED))

    for index, row in enumerate(rows):
        row_y = top + index * row_h
        label = s["comparison_labels"][row["key"]]
        body.append(text(chart_left - 12, row_y + 19, label, label_size, fill=INK, anchor="end"))
        for bar_index, (series, color) in enumerate((("primary", "#175cd3"), ("hyperfine", "#f79009"))):
            value = row[series]
            y = row_y + 4 + bar_index * 20
            body.append(rect(chart_left, y, x_for(value) - chart_left, 14, color, radius=3, opacity=0.9))
            body.append(text(x_for(value) + 7, y + 11, f"{format_factor(value, locale)}×", 10, fill=MUTED, family=MONO))

    axis_label_x = chart_left + chart_w
    axis_label_y = top - 18 if not mobile else axis_end + 42
    body.append(text(axis_label_x, axis_label_y, s["speedup_vs_serial"], 11, fill=MUTED, anchor="end"))
    body.append(text(28, height - 18, s["validation_source"].format(date=measured), 11, fill=MUTED))
    title = s["validation_title"]
    return svg_doc(width, height, title, title, body)


def render_all(data_dir: Path = ROOT / "data", figures_dir: Path = ROOT / "figures") -> list[Path]:
    figures_dir.mkdir(parents=True, exist_ok=True)
    renderers = [
        ("pytest-runtime-scaling", render_runtime_scaling),
        ("pytest-benchmark-spread", render_benchmark_spread),
        ("pytest-instrument-validation", render_instrument_validation),
        ("pytest-coverage-cost", render_coverage_cost),
        ("pytest-coverage-spread", render_coverage_spread),
        ("pytest-worker-schedule", render_worker_schedule),
    ]
    written: list[Path] = []
    for stem, renderer in renderers:
        for locale in ("en", "es"):
            for mobile in (False, True):
                suffix = "-mobile" if mobile else ""
                lang_suffix = ".es" if locale == "es" else ""
                path = figures_dir / f"{stem}{suffix}{lang_suffix}.svg"
                path.write_text(renderer(data_dir, locale, mobile), encoding="utf-8")
                written.append(path)
    return written


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=ROOT / "data")
    parser.add_argument("--figures", type=Path, default=ROOT / "figures")
    args = parser.parse_args()
    written = render_all(args.data, args.figures)
    print(f"rendered {len(written)} figures")


if __name__ == "__main__":
    main()
