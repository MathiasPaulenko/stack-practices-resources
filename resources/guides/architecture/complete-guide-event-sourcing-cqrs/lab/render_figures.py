"""Render localized SVG evidence charts from the measured laboratory datasets."""
from __future__ import annotations

import csv
import html
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path
from typing import Any

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d0d5dd"
FONT = "Inter,Arial,sans-serif"
MONO = "Consolas,Menlo,monospace"
CADENCE_COLORS = {0: "#d92d20", 20: "#f79009", 100: "#175cd3", 500: "#12b76a"}
STREAM_LENGTHS = [7, 123, 997, 4997]
PAYLOAD_ORDER = ["small", "medium"]
BACKEND_ORDER = ["postgresql", "kurrentdb"]

STRINGS = {
    "en": {
        "replay_title": "Snapshots turn replay into a tail problem",
        "replay_title_mobile": ["Snapshots turn replay", "into a tail problem"],
        "replay_sub": "Median warm load time, log/log scale · measured {date}",
        "replay_sub_mobile": "Median warm load time, log/log · measured {date}",
        "events_in_stream": "events in stream",
        "milliseconds": "ms",
        "no_snapshot": "no snapshot",
        "every": "every {count}",
        "small_payload": "256 B events",
        "medium_payload": "2 KiB events",
        "replay_source": "Source: replay-latency.csv · five timed reads per cell after one warm-up · measured {date}",
        "replay_source_mobile_1": "Source: replay-latency.csv · five timed reads per cell",
        "replay_source_mobile_2": "after one warm-up · measured {date}",
        "budget_title": "Snapshot cadence decides which replay budgets are reachable",
        "budget_title_mobile": ["Snapshot cadence decides which", "replay budgets are reachable"],
        "budget_sub": "p95 warm load time by stream length, cadence, backend, and payload · measured {date}",
        "budget_sub_mobile": "p95 warm load time · measured {date}",
        "stream_events": "{count} events",
        "snapshot_cadence": "snapshot cadence",
        "no_snapshot_short": "none",
        "compact_backend_note": "PG = PostgreSQL · KDB = KurrentDB",
        "budget_source": "Source: snapshot-sensitivity.csv · local warm-cache p95, five timed reads per cell · measured {date}",
        "budget_source_mobile_1": "Source: snapshot-sensitivity.csv · local warm-cache p95",
        "budget_source_mobile_2": "five timed reads per cell · measured {date}",
        "lag_title": "Projections fall behind fast, then drain predictably",
        "lag_title_mobile": ["Projections fall behind fast,", "then drain predictably"],
        "lag_sub": "{events}-event burst, batch size {batch} · measured {date}",
        "lag_panel": "live lag during the burst",
        "rebuild_panel": "cold rebuild cost",
        "elapsed_seconds": "elapsed seconds",
        "lag_events": "lagging events",
        "backlog": "backlog",
        "writer_finished": "writer finished at {seconds}s",
        "catchup": "caught up in {seconds}s",
        "lag_source": "Source: projection-lag.csv + rebuild-times.csv · PostgreSQL projection harness · measured {date}",
        "lag_source_mobile_1": "Source: projection-lag.csv + rebuild-times.csv",
        "lag_source_mobile_2": "PostgreSQL projection harness · measured {date}",
    },
    "es": {
        "replay_title": "Los snapshots convierten el replay en un problema de cola",
        "replay_title_mobile": ["Los snapshots convierten el replay", "en un problema de cola"],
        "replay_sub": "Tiempo mediano de carga en caliente, escala log/log · medido el {date}",
        "replay_sub_mobile": "Mediana de carga en caliente, log/log · medido el {date}",
        "events_in_stream": "eventos en el stream",
        "milliseconds": "ms",
        "no_snapshot": "sin snapshot",
        "every": "cada {count}",
        "small_payload": "eventos de 256 B",
        "medium_payload": "eventos de 2 KiB",
        "replay_source": "Fuente: replay-latency.csv · cinco lecturas medidas por celda tras un warm-up · medido el {date}",
        "replay_source_mobile_1": "Fuente: replay-latency.csv · cinco lecturas por celda",
        "replay_source_mobile_2": "tras un warm-up · medido el {date}",
        "budget_title": "La cadencia de snapshots decide qué presupuestos de replay son alcanzables",
        "budget_title_mobile": ["La cadencia de snapshots decide qué", "presupuestos de replay son alcanzables"],
        "budget_sub": "Tiempo p95 de carga en caliente por longitud, cadencia, backend y payload · medido el {date}",
        "budget_sub_mobile": "Tiempo p95 de carga en caliente · medido el {date}",
        "stream_events": "{count} eventos",
        "snapshot_cadence": "cadencia de snapshot",
        "no_snapshot_short": "sin",
        "compact_backend_note": "PG = PostgreSQL · KDB = KurrentDB",
        "budget_source": "Fuente: snapshot-sensitivity.csv · p95 local en caliente, cinco lecturas medidas por celda · medido el {date}",
        "budget_source_mobile_1": "Fuente: snapshot-sensitivity.csv · p95 local en caliente",
        "budget_source_mobile_2": "cinco lecturas por celda · medido el {date}",
        "lag_title": "Las proyecciones se atrasan rápido y luego drenan de forma predecible",
        "lag_title_mobile": ["Las proyecciones se atrasan rápido", "y drenan de forma predecible"],
        "lag_sub": "Ráfaga de {events} eventos, batch de {batch} · medido el {date}",
        "lag_panel": "lag en vivo durante la ráfaga",
        "rebuild_panel": "coste de rebuild en frío",
        "elapsed_seconds": "segundos transcurridos",
        "lag_events": "eventos atrasados",
        "backlog": "backlog",
        "writer_finished": "writer terminó a los {seconds}s",
        "catchup": "alcanzó el tail en {seconds}s",
        "lag_source": "Fuente: projection-lag.csv + rebuild-times.csv · harness de proyección PostgreSQL · medido el {date}",
        "lag_source_mobile_1": "Fuente: projection-lag.csv + rebuild-times.csv",
        "lag_source_mobile_2": "harness de proyección PostgreSQL · medido el {date}",
    },
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def text(
    x: float,
    y: float,
    value: object,
    size: int,
    fill: str = INK,
    weight: int = 400,
    family: str = FONT,
    anchor: str = "start",
) -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" fill="{fill}" '
        f'font-weight="{weight}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def rect(x: float, y: float, w: float, h: float, fill: str, radius: float = 0, opacity: float = 1.0) -> str:
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0.1):.1f}" height="{h:.1f}" rx="{radius}" '
        f'fill="{fill}" opacity="{opacity}"/>'
    )


def line(x1: float, y1: float, x2: float, y2: float, stroke: str = GRID, width: float = 1, dash: str | None = None) -> str:
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
        f'stroke="{stroke}" stroke-width="{width}"{dash_attr}/>'
    )


def circle(cx: float, cy: float, radius: float, fill: str) -> str:
    return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius:.1f}" fill="{fill}"/>'


def svg_doc(width: int, height: int, title: str, aria: str, body: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(aria)}">'
        f'<title>{esc(title)}</title>' + "".join(body) + "</svg>"
    )


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def measured_date(data_dir: Path) -> str:
    return str(read_json(data_dir / "methodology.json").get("measuredAt", "unknown"))


def format_number(value: float, locale: str, digits: int = 1) -> str:
    formatted = f"{value:.{digits}f}"
    if digits > 0:
        formatted = formatted.rstrip("0").rstrip(".")
    return formatted.replace(".", ",") if locale == "es" else formatted


def format_integer(value: int | float, locale: str) -> str:
    grouped = f"{int(value):,}"
    return grouped.replace(",", ".") if locale == "es" else grouped


def add_header(body: list[str], strings: dict[str, str], key: str, subtitle: str, mobile: bool) -> None:
    if mobile:
        y = 30
        for title_line in strings.get(f"{key}_mobile", [strings[key]]):
            body.append(text(28, y, title_line, 20, weight=700))
            y += 22
        body.append(text(28, y + 5, subtitle, 14, fill=MUTED))
    else:
        body.append(text(28, 40, strings[key], 24, weight=700))
        body.append(text(28, 66, subtitle, 16, fill=MUTED))


def replay_index(rows: list[dict[str, str]]) -> dict[tuple[str, str, int, int], float]:
    return {
        (row["backend"], row["payload_class"], int(row["stream_length"]), int(row["snapshot_cadence"])): float(row["median_ms"])
        for row in rows
    }


def nice_log_ticks(min_value: float, max_value: float) -> list[float]:
    low = math.floor(math.log10(max(min_value, 0.01)))
    high = math.ceil(math.log10(max(max_value, 0.01)))
    return [10**power for power in range(low, high + 1)]


def render_replay_panel(
    body: list[str],
    rows: dict[tuple[str, str, int, int], float],
    backend: str,
    payload_class: str,
    left: float,
    top: float,
    width: float,
    height: float,
    locale: str,
    show_x_label: bool,
    mobile: bool,
) -> None:
    values = [
        rows[(backend, payload_class, length, cadence)]
        for length in STREAM_LENGTHS
        for cadence in CADENCE_COLORS
        if (backend, payload_class, length, cadence) in rows
    ]
    if not values:
        return
    min_y = min(values) * 0.75
    max_y = max(values) * 1.3
    min_x = math.log10(min(STREAM_LENGTHS))
    max_x = math.log10(max(STREAM_LENGTHS))
    min_log_y = math.log10(max(min_y, 0.01))
    max_log_y = math.log10(max_y)

    def x_pos(length: int) -> float:
        return left + ((math.log10(length) - min_x) / (max_x - min_x)) * width

    def y_pos(value: float) -> float:
        return top + height - ((math.log10(max(value, 0.01)) - min_log_y) / (max_log_y - min_log_y)) * height

    for tick in nice_log_ticks(min_y, max_y):
        if tick < min_y or tick > max_y:
            continue
        y = y_pos(tick)
        if top - 1 <= y <= top + height + 1:
            body.append(line(left, y, left + width, y))
            body.append(text(left - 7, y + 4, format_number(tick, locale), 13 if mobile else 15, fill=MUTED, anchor="end"))
    for length in STREAM_LENGTHS:
        x = x_pos(length)
        body.append(line(x, top, x, top + height, stroke="#e7eaf0", width=0.7))
        if show_x_label:
            body.append(text(x, top + height + 16, format_integer(length, locale), 13 if mobile else 15, fill=MUTED, anchor="middle"))
    body.append(line(left, top + height, left + width, top + height, stroke=INK, width=0.8))
    body.append(line(left, top, left, top + height, stroke=INK, width=0.8))

    for cadence, color in CADENCE_COLORS.items():
        points: list[tuple[float, float]] = []
        for length in STREAM_LENGTHS:
            key = (backend, payload_class, length, cadence)
            if key in rows:
                points.append((x_pos(length), y_pos(rows[key])))
        if len(points) < 2:
            continue
        path = " ".join(f"{'M' if index == 0 else 'L'}{x:.1f},{y:.1f}" for index, (x, y) in enumerate(points))
        body.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2" stroke-linejoin="round"/>')
        for x, y in points:
            body.append(circle(x, y, 2.6, color))

    backend_label = "PostgreSQL" if backend == "postgresql" else "KurrentDB"
    payload_label = STRINGS[locale][f"{payload_class}_payload"]
    body.append(text(left, top - 10, f"{backend_label} · {payload_label}", 15 if mobile else 17, weight=650))
    if show_x_label:
        body.append(text(left + width / 2, top + height + 36, STRINGS[locale]["events_in_stream"], 14 if mobile else 16, fill=MUTED, anchor="middle"))


def render_replay_chart(data_dir: Path, locale: str, mobile: bool) -> str:
    strings = STRINGS[locale]
    measured = measured_date(data_dir)
    rows = replay_index(read_csv(data_dir / "replay-latency.csv"))
    width, height = (430, 900) if mobile else (1120, 560)
    body = [rect(0, 0, width, height, "#ffffff")]
    subtitle_key = "replay_sub_mobile" if mobile else "replay_sub"
    add_header(body, strings, "replay_title", strings[subtitle_key].format(date=measured), mobile)

    if mobile:
        panel_width = 350
        panel_height = 130
        panel_left = 56
        start_y = 112
        step = 176
    else:
        panel_width = 440
        panel_height = 150
        positions = {
            ("postgresql", "small"): (72, 108),
            ("kurrentdb", "small"): (612, 108),
            ("postgresql", "medium"): (72, 308),
            ("kurrentdb", "medium"): (612, 308),
        }
    for row_index, payload_class in enumerate(PAYLOAD_ORDER):
        for backend in BACKEND_ORDER:
            if mobile:
                panel_index = row_index * 2 + BACKEND_ORDER.index(backend)
                left, top = panel_left, start_y + panel_index * step
                show_x = panel_index == 3
            else:
                left, top = positions[(backend, payload_class)]
                show_x = row_index == 1
            render_replay_panel(
                body,
                rows,
                backend,
                payload_class,
                left,
                top,
                panel_width,
                panel_height,
                locale,
                show_x,
                mobile,
            )

    legend_y = height - 42 if not mobile else height - 64
    legend_x = 30
    for cadence in [0, 20, 100, 500]:
        label = strings["no_snapshot"] if cadence == 0 else strings["every"].format(count=cadence)
        body.append(line(legend_x, legend_y - 4, legend_x + 22, legend_y - 4, stroke=CADENCE_COLORS[cadence], width=2.5))
        body.append(text(legend_x + 28, legend_y, label, 14 if mobile else 16, fill=MUTED))
        legend_x += 122 if mobile else 150
        if mobile and cadence == 100:
            legend_x = 30
            legend_y += 18
    if mobile:
        body.append(text(28, height - 28, strings["replay_source_mobile_1"], 11, fill=MUTED, family=MONO))
        body.append(text(28, height - 8, strings["replay_source_mobile_2"].format(date=measured), 11, fill=MUTED, family=MONO))
    else:
        body.append(text(28, height - 12, strings["replay_source"].format(date=measured), 13, fill=MUTED, family=MONO))
    return svg_doc(width, height, strings["replay_title"], strings["replay_title"], body)


def downsample(rows: list[dict[str, str]], maximum: int = 260) -> list[dict[str, str]]:
    if len(rows) <= maximum:
        return rows
    step = len(rows) / maximum
    sampled = [rows[int(index * step)] for index in range(maximum)]
    if sampled[-1] is not rows[-1]:
        sampled.append(rows[-1])
    return sampled


def median_rebuilds(rows: list[dict[str, str]]) -> list[tuple[int, float, float]]:
    grouped: dict[int, list[tuple[float, float]]] = defaultdict(list)
    for row in rows:
        grouped[int(row["backlog_events"])].append((float(row["elapsed_ms"]), float(row["events_per_second"])))
    return [
        (size, statistics.median([item[0] for item in values]), statistics.median([item[1] for item in values]))
        for size, values in sorted(grouped.items())
    ]


def render_lag_panel(
    body: list[str],
    rows: list[dict[str, str]],
    meta: dict[str, Any],
    left: float,
    top: float,
    width: float,
    height: float,
    locale: str,
    mobile: bool,
) -> None:
    strings = STRINGS[locale]
    rows = downsample(rows)
    max_x = max(float(row["elapsed_ms"]) for row in rows) * 1.04
    max_y = max(float(row["lag_events"]) for row in rows) * 1.08

    def x_pos(ms: float) -> float:
        return left + (ms / max_x) * width

    def y_pos(lag: float) -> float:
        return top + height - (lag / max_y) * height

    for fraction in [0, 0.25, 0.5, 0.75, 1]:
        y = top + height - fraction * height
        lag_value = max_y * fraction
        body.append(line(left, y, left + width, y))
        body.append(text(left - 8, y + 4, format_integer(lag_value, locale), 13 if mobile else 15, fill=MUTED, anchor="end"))
    for fraction in [0, 0.25, 0.5, 0.75, 1]:
        x = left + fraction * width
        seconds = (max_x * fraction) / 1000
        body.append(text(x, top + height + 17, format_number(seconds, locale), 13 if mobile else 15, fill=MUTED, anchor="middle"))
    points = " ".join(
        f"{x_pos(float(row['elapsed_ms'])):.1f},{y_pos(float(row['lag_events'])):.1f}" for row in rows
    )
    body.append(f'<polyline points="{points}" fill="none" stroke="#175cd3" stroke-width="2.2"/>')
    writer_ms = float(meta.get("writerFinishedMs", 0))
    if writer_ms:
        x = x_pos(writer_ms)
        body.append(line(x, top, x, top + height, stroke="#f79009", width=1.6, dash="4 4"))
        body.append(text(min(x + 5, left + width - 170), top + 16, strings["writer_finished"].format(seconds=format_number(writer_ms / 1000, locale)), 12 if mobile else 13, fill="#9a6700"))
    catchup_ms = float(meta.get("catchupMs", 0))
    body.append(text(left, top - 10, strings["lag_panel"], 15 if mobile else 17, weight=650))
    body.append(text(left + width, top - 10, strings["catchup"].format(seconds=format_number(catchup_ms / 1000, locale)), 12 if mobile else 13, fill=MUTED, anchor="end"))
    body.append(text(left + width / 2, top + height + 38, strings["elapsed_seconds"], 14 if mobile else 16, fill=MUTED, anchor="middle"))
    label_x = left - 52
    label_y = top + height / 2
    body.append(
        f'<text x="{label_x:.1f}" y="{label_y:.1f}" font-family="{FONT}" font-size="{14 if mobile else 16}" fill="{MUTED}" '
        f'text-anchor="middle" transform="rotate(-90 {label_x:.1f} {label_y:.1f})">{esc(strings["lag_events"])}</text>'
    )


def render_rebuild_panel(
    body: list[str],
    rows: list[tuple[int, float, float]],
    left: float,
    top: float,
    width: float,
    height: float,
    locale: str,
    mobile: bool,
) -> None:
    strings = STRINGS[locale]
    max_ms = max((row[1] for row in rows), default=1)
    bar_height = min(42, height / max(len(rows), 1) - 16)
    gap = (height - len(rows) * bar_height) / max(len(rows) - 1, 1) if len(rows) > 1 else 0
    body.append(text(left, top - 10, strings["rebuild_panel"], 15 if mobile else 17, weight=650))
    for index, (size, elapsed_ms, throughput) in enumerate(rows):
        y = top + index * (bar_height + gap)
        bar_width = (elapsed_ms / max_ms) * (width - 200)
        body.append(text(left, y + bar_height * 0.62, format_integer(size, locale), 14 if mobile else 16, fill=MUTED))
        body.append(rect(left + 72, y, bar_width, bar_height, "#12b76a", radius=4, opacity=0.88))
        label = f"{format_number(elapsed_ms / 1000, locale, digits=2)}s · {format_integer(throughput, locale)} ev/s"
        body.append(text(left + 82 + bar_width, y + bar_height * 0.62, label, 12 if mobile else 13, fill=INK))
    body.append(text(left, top + height + 38, strings["backlog"], 14 if mobile else 16, fill=MUTED))


def render_lag_chart(data_dir: Path, locale: str, mobile: bool) -> str:
    strings = STRINGS[locale]
    measured = measured_date(data_dir)
    lag_rows = read_csv(data_dir / "projection-lag.csv")
    meta = read_json(data_dir / "projection-lag-meta.json")
    rebuild_rows = median_rebuilds(read_csv(data_dir / "rebuild-times.csv"))
    width, height = (430, 760) if mobile else (1120, 520)
    body = [rect(0, 0, width, height, "#ffffff")]
    total_events = format_integer(int(meta.get("totalEvents", 0)), locale)
    subtitle = strings["lag_sub"].format(events=total_events, batch=meta.get("batchSize", "?"), date=measured)
    add_header(body, strings, "lag_title", subtitle, mobile)
    if mobile:
        render_lag_panel(body, lag_rows, meta, 64, 128, 330, 210, locale, mobile=True)
        render_rebuild_panel(body, rebuild_rows, 34, 452, 350, 170, locale, mobile=True)
    else:
        render_lag_panel(body, lag_rows, meta, 88, 126, 610, 282, locale, mobile=False)
        render_rebuild_panel(body, rebuild_rows, 780, 136, 300, 220, locale, mobile=False)
    if mobile:
        body.append(text(28, height - 32, strings["lag_source_mobile_1"], 11, fill=MUTED, family=MONO))
        body.append(text(28, height - 12, strings["lag_source_mobile_2"].format(date=measured), 11, fill=MUTED, family=MONO))
    else:
        body.append(text(28, height - 16, strings["lag_source"].format(date=measured), 13, fill=MUTED, family=MONO))
    return svg_doc(width, height, strings["lag_title"], strings["lag_title"], body)


def budget_fill(p95_ms: float) -> str:
    if p95_ms <= 10:
        return "#dcfae6"
    if p95_ms <= 25:
        return "#ecfccb"
    if p95_ms <= 50:
        return "#fef0c7"
    if p95_ms <= 100:
        return "#fee4e2"
    return "#fecdca"


def budget_border(p95_ms: float) -> str:
    if p95_ms <= 10:
        return "#12b76a"
    if p95_ms <= 25:
        return "#84cc16"
    if p95_ms <= 50:
        return "#f79009"
    if p95_ms <= 100:
        return "#f04438"
    return "#b42318"


def compact_ms(value: float, locale: str) -> str:
    if value >= 100:
        return format_number(value, locale, digits=0)
    return format_number(value, locale, digits=1)


def backend_payload_rows() -> list[tuple[str, str, str, str]]:
    return [
        ("postgresql", "small", "PostgreSQL · 256 B", "PG 256 B"),
        ("postgresql", "medium", "PostgreSQL · 2 KiB", "PG 2 KiB"),
        ("kurrentdb", "small", "KurrentDB · 256 B", "KDB 256 B"),
        ("kurrentdb", "medium", "KurrentDB · 2 KiB", "KDB 2 KiB"),
    ]


def sensitivity_index(rows: list[dict[str, str]]) -> dict[tuple[str, str, int, int], float]:
    return {
        (row["backend"], row["payload_class"], int(row["stream_length"]), int(row["snapshot_cadence"])): float(row["p95_ms"])
        for row in rows
    }


def budget_cell(
    body: list[str],
    x: float,
    y: float,
    width: float,
    height: float,
    value: float,
    locale: str,
    mobile: bool,
) -> None:
    fill = budget_fill(value)
    stroke = budget_border(value)
    cell = rect(x + 2, y + 2, width - 4, height - 4, fill, radius=6)
    cell = cell.replace("/>", f' stroke="{stroke}" stroke-width="1" data-budget-cell="true"/>')
    body.append(cell)
    body.append(
        text(
            x + width / 2,
            y + height / 2 + (4 if mobile else 5),
            compact_ms(value, locale),
            11 if mobile else 13,
            fill=INK,
            weight=650,
            family=MONO,
            anchor="middle",
        )
    )


def add_budget_legend(body: list[str], x: float, y: float, mobile: bool) -> None:
    entries = [
        ("≤10 ms", "#dcfae6", "#12b76a"),
        ("≤25 ms", "#ecfccb", "#84cc16"),
        ("≤50 ms", "#fef0c7", "#f79009"),
        ("≤100 ms", "#fee4e2", "#f04438"),
        (">100 ms", "#fecdca", "#b42318"),
    ]
    cursor_x = x
    cursor_y = y
    for index, (label, fill, stroke) in enumerate(entries):
        body.append(rect(cursor_x, cursor_y - 12, 18, 14, fill, radius=3))
        body[-1] = body[-1].replace("/>", f' stroke="{stroke}" stroke-width="1"/>')
        body.append(text(cursor_x + 24, cursor_y, label, 12 if mobile else 13, fill=MUTED, family=MONO))
        cursor_x += 88 if mobile else 102
        if mobile and index == 2:
            cursor_x = x
            cursor_y += 22


def render_snapshot_budget_desktop(
    body: list[str],
    rows: dict[tuple[str, str, int, int], float],
    strings: dict[str, str],
    locale: str,
) -> None:
    cell_w = 54
    row_h = 72
    left = 165
    top = 150
    cadences = [0, 20, 100, 500]

    add_budget_legend(body, 30, 100, mobile=False)
    for stream_index, length in enumerate(STREAM_LENGTHS):
        group_x = left + stream_index * len(cadences) * cell_w
        body.append(
            text(
                group_x + len(cadences) * cell_w / 2,
                119,
                strings["stream_events"].format(count=format_integer(length, locale)),
                14,
                weight=650,
                anchor="middle",
            )
        )
        for cadence_index, cadence in enumerate(cadences):
            x = group_x + cadence_index * cell_w
            label = strings["no_snapshot_short"] if cadence == 0 else str(cadence)
            body.append(text(x + cell_w / 2, 139, label, 12, fill=MUTED, family=MONO, anchor="middle"))

    for row_index, (backend, payload_class, label, _) in enumerate(backend_payload_rows()):
        row_y = top + row_index * row_h
        body.append(text(30, row_y + row_h / 2 + 5, label, 14, weight=650))
        for stream_index, length in enumerate(STREAM_LENGTHS):
            for cadence_index, cadence in enumerate(cadences):
                x = left + (stream_index * len(cadences) + cadence_index) * cell_w
                value = rows[(backend, payload_class, length, cadence)]
                budget_cell(body, x, row_y + 4, cell_w, 62, value, locale, mobile=False)
        if row_index == 1:
            body.append(line(28, row_y + row_h, 1020, row_y + row_h, stroke="#e7eaf0", width=1))

    body.append(text(left + len(cadences) * len(STREAM_LENGTHS) * cell_w / 2, 474, strings["snapshot_cadence"], 14, fill=MUTED, anchor="middle"))


def render_snapshot_budget_mobile(
    body: list[str],
    rows: dict[tuple[str, str, int, int], float],
    strings: dict[str, str],
    locale: str,
) -> None:
    cadences = [0, 20, 100, 500]
    cell_w = 76
    row_h = 39
    panel_left = 28
    cells_left = 104
    panel_top = 164
    panel_step = 200

    add_budget_legend(body, 28, 112, mobile=True)
    body.append(text(28, 145, strings["compact_backend_note"], 11, fill=MUTED, family=MONO))

    for stream_index, length in enumerate(STREAM_LENGTHS):
        top = panel_top + stream_index * panel_step
        body.append(
            text(
                panel_left,
                top,
                strings["stream_events"].format(count=format_integer(length, locale)),
                15,
                weight=700,
            )
        )
        for cadence_index, cadence in enumerate(cadences):
            x = cells_left + cadence_index * cell_w
            label = strings["no_snapshot_short"] if cadence == 0 else str(cadence)
            body.append(text(x + cell_w / 2, top + 18, label, 11, fill=MUTED, family=MONO, anchor="middle"))
        for row_index, (backend, payload_class, _, compact_label) in enumerate(backend_payload_rows()):
            row_y = top + 28 + row_index * row_h
            body.append(text(panel_left, row_y + 22, compact_label, 11, weight=650))
            for cadence_index, cadence in enumerate(cadences):
                x = cells_left + cadence_index * cell_w
                value = rows[(backend, payload_class, length, cadence)]
                budget_cell(body, x, row_y, cell_w, 34, value, locale, mobile=True)


def render_snapshot_budget_chart(data_dir: Path, locale: str, mobile: bool) -> str:
    strings = STRINGS[locale]
    measured = measured_date(data_dir)
    rows = sensitivity_index(read_csv(data_dir / "snapshot-sensitivity.csv"))
    width, height = (430, 990) if mobile else (1120, 540)
    body = [rect(0, 0, width, height, "#ffffff")]
    subtitle_key = "budget_sub_mobile" if mobile else "budget_sub"
    add_header(body, strings, "budget_title", strings[subtitle_key].format(date=measured), mobile)
    if mobile:
        render_snapshot_budget_mobile(body, rows, strings, locale)
    else:
        render_snapshot_budget_desktop(body, rows, strings, locale)
    if mobile:
        body.append(text(28, height - 28, strings["budget_source_mobile_1"], 11, fill=MUTED, family=MONO))
        body.append(text(28, height - 8, strings["budget_source_mobile_2"].format(date=measured), 11, fill=MUTED, family=MONO))
    else:
        body.append(text(28, height - 14, strings["budget_source"].format(date=measured), 13, fill=MUTED, family=MONO))
    return svg_doc(width, height, strings["budget_title"], strings["budget_title"], body)


def render_all(root: Path) -> None:
    data_dir = root / "data"
    figures_dir = root / "figures"
    figures_dir.mkdir(exist_ok=True)
    for locale in ["en", "es"]:
        suffix = "" if locale == "en" else ".es"
        for mobile in [False, True]:
            mobile_suffix = "-mobile" if mobile else ""
            replay = render_replay_chart(data_dir, locale, mobile)
            lag = render_lag_chart(data_dir, locale, mobile)
            budget = render_snapshot_budget_chart(data_dir, locale, mobile)
            (figures_dir / f"event-sourcing-replay-cost{mobile_suffix}{suffix}.svg").write_text(replay, encoding="utf-8")
            (figures_dir / f"event-sourcing-projection-catchup{mobile_suffix}{suffix}.svg").write_text(lag, encoding="utf-8")
            (figures_dir / f"event-sourcing-snapshot-budget{mobile_suffix}{suffix}.svg").write_text(budget, encoding="utf-8")


def main(root: Path | None = None) -> None:
    render_all(root or Path(__file__).resolve().parents[1])


if __name__ == "__main__":
    main()
