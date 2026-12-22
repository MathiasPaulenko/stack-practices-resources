#!/usr/bin/env python3
"""Render the guide's SVG charts from the measured JSON dataset."""

import json
import statistics
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
DATA_PATH = RESULTS / "redis-production-measurements.json"

INK = "#0f172a"
MUTED = "#64748b"
GRID = "#e2e8f0"
BLUE = "#2563eb"
ORANGE = "#f97316"
GREEN = "#059669"
RED = "#dc2626"
PURPLE = "#7c3aed"


def load_data():
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def text(x, y, value, size=11, fill=MUTED, weight=None, anchor=None):
    attrs = [
        f'x="{x}"',
        f'y="{y}"',
        'font-family="Inter,Arial,sans-serif"',
        f'font-size="{size}"',
        f'fill="{fill}"',
    ]
    if weight:
        attrs.append(f'font-weight="{weight}"')
    if anchor:
        attrs.append(f'text-anchor="{anchor}"')
    return f"<text {' '.join(attrs)}>{escape(str(value))}</text>"


def line(x1, y1, x2, y2, stroke=GRID, width=1):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{width}"/>'


def rect(x, y, width, height, fill, rx=3):
    return f'<rect x="{x}" y="{y}" width="{max(width, 0)}" height="{height}" rx="{rx}" fill="{fill}"/>'


def circle(cx, cy, r, fill, stroke="#fff"):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="1"/>'


def svg(width, height, title, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="{escape(title)}"><rect width="100%" height="100%" fill="#fff"/>{body}</svg>'
    )


def write_chart(name, width, height, title, body):
    path = RESULTS / name
    path.write_text(svg(width, height, title, body), encoding="utf-8")


def x_scale(value, max_value, left, right):
    if max_value <= 0:
        return left
    return left + (right - left) * value / max_value


def axis(max_value, left, right, top, bottom, ticks, formatter):
    parts = []
    for tick in ticks:
        if tick > max_value:
            continue
        x = round(x_scale(tick, max_value, left, right), 2)
        parts.append(line(x, top, x, bottom))
        parts.append(text(x, bottom + 17, formatter(tick), anchor="middle"))
    return parts


def nice_ticks(max_value):
    if max_value <= 0:
        return [0]
    rough = max_value / 5
    magnitude = 10 ** int(__import__("math").floor(__import__("math").log10(rough)))
    for multiple in (1, 2, 5, 10):
        if rough <= multiple * magnitude:
            step = multiple * magnitude
            break
    count = int(max_value / step) + 1
    return [i * step for i in range(count + 1)]


def render_failover(data, lang="en", mobile=False):
    runs = data["experiments"]["failover"]["runs"]
    groups = []
    for down_after in sorted({row["downAfterMs"] for row in runs}):
        values = [row["outageMs"] for row in runs if row["downAfterMs"] == down_after]
        groups.append({
            "downAfterMs": down_after,
            "values": values,
            "mean": statistics.mean(values),
            "rejected": sum(row["writesRejected"] for row in runs if row["downAfterMs"] == down_after),
        })
    width = 430 if mobile else 920
    height = 390 if mobile else 380
    left = 118 if mobile else 170
    right = width - 28
    top = 104
    row_h = 76 if mobile else 82
    bottom = top + row_h * len(groups) - 18
    max_seconds = max(row["outageMs"] for row in runs) / 1000 * 1.1
    if lang == "es":
        title = "El failover visible sigue el down-after, más la promoción"
        display_title = "El failover sigue el down-after" if mobile else title
        subtitle = (
            f"Redis 8.2.0 · medido {data['methodology']['measuredAt']} · Docker local"
            if mobile
            else f"Redis 8.2.0 · medido {data['methodology']['measuredAt']} · Docker local, 1 primary + 2 réplicas"
        )
        rejected_label = "rechazadas en total"
        mean_label = "media"
    else:
        title = "Client-visible failover tracks down-after, plus promotion"
        display_title = "Failover tracks down-after" if mobile else title
        subtitle = (
            f"Redis 8.2.0 · measured {data['methodology']['measuredAt']} · local Docker"
            if mobile
            else f"Redis 8.2.0 · measured {data['methodology']['measuredAt']} · local Docker, 1 primary + 2 replicas"
        )
        rejected_label = "rejected across the runs"
        mean_label = "mean"
    parts = [text(20, 34, display_title, size=18 if mobile else 21, fill=INK, weight=700), text(20, 58, subtitle)]
    parts.extend(axis(max_seconds, left, right, top, bottom, nice_ticks(max_seconds), lambda v: f"{v:g}s"))
    for index, group in enumerate(groups):
        y = top + index * row_h + 12
        label_y = y + 15
        parts.append(text(20, label_y, f"down-after {group['downAfterMs']/1000:g}s", size=11 if mobile else 12, fill=INK, weight=600))
        bar_end = x_scale(group["mean"] / 1000, max_seconds, left, right)
        parts.append(rect(left, y, bar_end - left, 22, BLUE))
        parts.append(text(min(bar_end + 8, right - 55), y + 16, f"{mean_label} {group['mean']/1000:.2f}s", size=10 if mobile else 11, fill=INK, weight=700))
        for offset, value in enumerate(group["values"]):
            x = x_scale(value / 1000, max_seconds, left, right)
            parts.append(circle(x, y + 31 + offset * 7, 3, ORANGE))
        parts.append(text(left, y + 48, f"n={len(group['values'])} · {group['rejected']} {rejected_label}", size=10 if mobile else 11))
    if lang == "es":
        note = (
            "Barras: media; puntos: ejecuciones. Docker muestra forma, no SLOs."
            if mobile
            else "Barras: media; puntos naranjas: corridas individuales. El entorno mide forma y orden de magnitud."
        )
    else:
        note = (
            "Bars are means; dots are runs. Local Docker shows shape, not SLOs."
            if mobile
            else "Bars are means; orange dots are individual runs. The environment measures shape and order of magnitude."
        )
    parts.append(text(20, height - 16, note, size=10 if mobile else 11))
    suffix = "-mobile" if mobile else ""
    lang_suffix = ".es" if lang == "es" else ""
    write_chart(f"redis-sentinel-failover{suffix}{lang_suffix}.svg", width, height, title, "".join(parts))


def render_memory(data, lang="en", mobile=False):
    rows = data["experiments"]["memorySerialization"]
    width = 430 if mobile else 920
    height = 510 if mobile else 470
    left = 126 if mobile else 170
    right = width - 30
    top = 106
    row_h = 34 if mobile else 32
    group_gap = 18
    bottom = top + len(rows) * row_h + 2 * group_gap
    max_bytes = max(row["bytesPerObject"] for row in rows) * 1.08
    if lang == "es":
        title = "El formato cambia el coste de memoria por objeto"
        display_title = "El formato cambia el coste de memoria" if mobile else title
        subtitle = (
            f"1.500 objetos por brazo · Redis 8.2.0 · medido {data['methodology']['measuredAt']}"
            if mobile
            else f"Mismo corpus de 1.500 objetos por brazo · Redis 8.2.0 · medido {data['methodology']['measuredAt']}"
        )
        labels = {"small": "pequeño", "medium": "mediano", "large": "grande"}
        note = (
            "Derivado de used_memory; incluye overhead de Redis y allocator."
            if mobile
            else "Bytes por objeto derivados de used_memory en contenedores limpios; incluye overhead de Redis y allocator."
        )
    else:
        title = "Serialization format changes memory cost per object"
        display_title = "Serialization changes memory cost" if mobile else title
        subtitle = (
            f"1,500 objects per arm · Redis 8.2.0 · measured {data['methodology']['measuredAt']}"
            if mobile
            else f"Same 1,500-object corpus in each arm · Redis 8.2.0 · measured {data['methodology']['measuredAt']}"
        )
        labels = {"small": "small", "medium": "medium", "large": "large"}
        note = (
            "Derived from used_memory; Redis and allocator overhead included."
            if mobile
            else "Bytes per object derived from used_memory in clean containers; Redis and allocator overhead included."
        )
    colors = {"json": BLUE, "msgpack": GREEN, "hash": ORANGE}
    parts = [text(20, 34, display_title, size=17 if mobile else 21, fill=INK, weight=700), text(20, 58, subtitle)]
    legend_x = 20
    for encoding, color in colors.items():
        parts.append(rect(legend_x, 73, 14, 10, color, rx=2))
        parts.append(text(legend_x + 20, 82, encoding))
        legend_x += 92 if mobile else 112
    parts.extend(axis(max_bytes, left, right, top, bottom, nice_ticks(max_bytes), lambda v: f"{int(v)}" if v == int(v) else f"{v:g}"))
    y = top
    current_shape = None
    for row in rows:
        if row["shape"] != current_shape:
            if current_shape is not None:
                y += group_gap
            current_shape = row["shape"]
        x_end = x_scale(row["bytesPerObject"], max_bytes, left, right)
        label = f"{labels[row['shape']]} / {row['encoding']}"
        parts.append(text(20, y + 15, label, size=10 if mobile else 11, fill=INK, weight=600))
        parts.append(rect(left, y, x_end - left, 19, colors[row["encoding"]]))
        parts.append(text(min(x_end + 7, right - 48), y + 14, f"{row['bytesPerObject']:.0f} B", size=10, fill=INK, weight=700))
        y += row_h
    parts.append(text(20, height - 16, note, size=10 if mobile else 11))
    suffix = "-mobile" if mobile else ""
    lang_suffix = ".es" if lang == "es" else ""
    write_chart(f"redis-memory-serialization{suffix}{lang_suffix}.svg", width, height, title, "".join(parts))


def render_bgsave(data, lang="en", mobile=False):
    rows = data["experiments"]["bgsave"]
    width = 430 if mobile else 920
    height = 360 if mobile else 340
    left = 132 if mobile else 180
    right = width - 32
    top = 108
    group_h = 86 if mobile else 78
    bottom = top + len(rows) * group_h - 16
    max_latency = max(row["during"]["maxMs"] or 0 for row in rows) * 1.15
    max_latency = max(max_latency, 1)
    if lang == "es":
        title = "El fork aparece en el máximo, no siempre en el p99"
        display_title = "El fork aparece en el máximo" if mobile else title
        subtitle = (
            f"SET bajo snapshot · Redis 8.2.0 · medido {data['methodology']['measuredAt']}"
            if mobile
            else f"SET individual bajo snapshot · Redis 8.2.0 · medido {data['methodology']['measuredAt']} · Docker local"
        )
        before = "antes"
        during = "durante BGSAVE"
        note = (
            "Docker Desktop infla latencias; compara la forma, no SLOs."
            if mobile
            else "La virtualización de Docker Desktop infla latencias; compara la forma dentro de cada corrida, no con producción."
        )
    else:
        title = "Fork cost appears in the maximum, not always in p99"
        display_title = "Fork cost hits the maximum" if mobile else title
        subtitle = (
            f"SET writes during snapshot · Redis 8.2.0 · measured {data['methodology']['measuredAt']}"
            if mobile
            else f"Individual SET writes during snapshot · Redis 8.2.0 · measured {data['methodology']['measuredAt']} · local Docker"
        )
        before = "before"
        during = "during BGSAVE"
        note = (
            "Docker Desktop inflates latency; compare shape, not production SLOs."
            if mobile
            else "Docker Desktop virtualization inflates latency; compare the shape within each run, not with production."
        )
    parts = [text(20, 34, display_title, size=17 if mobile else 21, fill=INK, weight=700), text(20, 58, subtitle)]
    parts.append(rect(20, 73, 14, 10, BLUE, rx=2))
    parts.append(text(40, 82, before))
    parts.append(rect(112 if mobile else 130, 73, 14, 10, RED, rx=2))
    parts.append(text(132 if mobile else 150, 82, during))
    max_label_x = 236 if mobile else 270
    parts.append(circle(max_label_x, 78, 4, PURPLE))
    parts.append(text(max_label_x + 9, 82, "max during" if lang == "en" else "máx. durante"))
    parts.extend(axis(max_latency, left, right, top, bottom, nice_ticks(max_latency), lambda v: f"{v:g}ms"))
    for index, row in enumerate(rows):
        base_y = top + index * group_h
        label = f"{row['targetPayloadMb']} MiB payload"
        parts.append(text(20, base_y + 15, label, size=10 if mobile else 12, fill=INK, weight=600))
        for sub_index, (phase, color) in enumerate((("before", BLUE), ("during", RED))):
            y = base_y + sub_index * 27
            value = row[phase]["p99Ms"] or 0
            x_end = x_scale(value, max_latency, left, right)
            parts.append(rect(left, y, x_end - left, 18, color))
            parts.append(text(min(x_end + 7, right - 56), y + 13, f"p99 {value:.2f}ms", size=10, fill=INK, weight=700))
            if phase == "during" and row["during"]["maxMs"] is not None:
                max_x = x_scale(row["during"]["maxMs"], max_latency, left, right)
                parts.append(circle(max_x, y + 9, 5, PURPLE))
        parts.append(text(left, base_y + 63, f"fork {row['forkMs']:.2f}ms · max during {row['during']['maxMs']:.2f}ms", size=10 if mobile else 11))
    parts.append(text(20, height - 16, note, size=10 if mobile else 11))
    suffix = "-mobile" if mobile else ""
    lang_suffix = ".es" if lang == "es" else ""
    write_chart(f"redis-bgsave-latency{suffix}{lang_suffix}.svg", width, height, title, "".join(parts))


def main():
    if not DATA_PATH.exists():
        raise SystemExit(f"missing measured dataset: {DATA_PATH}")
    data = load_data()
    for lang in ("en", "es"):
        for mobile in (False, True):
            render_failover(data, lang, mobile)
            render_memory(data, lang, mobile)
            render_bgsave(data, lang, mobile)
    print("rendered Redis production SVG charts")


if __name__ == "__main__":
    main()
