"""Render localized SVG charts from the measured pytest benchmark data."""
from __future__ import annotations

import argparse
import html
import json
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


def render_all(data_dir: Path = ROOT / "data", figures_dir: Path = ROOT / "figures") -> list[Path]:
    figures_dir.mkdir(parents=True, exist_ok=True)
    renderers = [
        ("pytest-runtime-scaling", render_runtime_scaling),
        ("pytest-coverage-cost", render_coverage_cost),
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
