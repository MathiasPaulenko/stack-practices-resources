#!/usr/bin/env python3
"""Render the Kafka production guide's SVG charts from measured artifacts."""

import json
import math
import statistics
import textwrap
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
DATA_PATH = RESULTS / "kafka-production-measurements.json"

INK = "#0f172a"
MUTED = "#64748b"
GRID = "#e2e8f0"
BLUE = "#2563eb"
LIGHT_BLUE = "#93c5fd"
ORANGE = "#f97316"
GREEN = "#059669"
RED = "#dc2626"
PURPLE = "#7c3aed"


def load_data():
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def text(x, y, value, size=11, fill=MUTED, weight=None, anchor=None):
    attrs = [
        f'x="{x}"', f'y="{y}"', 'font-family="Inter,Arial,sans-serif"',
        f'font-size="{size}"', f'fill="{fill}"'
    ]
    if weight:
        attrs.append(f'font-weight="{weight}"')
    if anchor:
        attrs.append(f'text-anchor="{anchor}"')
    return f"<text {' '.join(attrs)}>{escape(str(value))}</text>"


def line(x1, y1, x2, y2, stroke=GRID, width=1, dash=None):
    attrs = [
        f'x1="{x1}"', f'y1="{y1}"', f'x2="{x2}"', f'y2="{y2}"',
        f'stroke="{stroke}"', f'stroke-width="{width}"'
    ]
    if dash:
        attrs.append(f'stroke-dasharray="{dash}"')
    return f"<line {' '.join(attrs)}/>"


def rect(x, y, width, height, fill, rx=3, opacity=None):
    attrs = [
        f'x="{x}"', f'y="{y}"', f'width="{max(width, 0)}"', f'height="{height}"',
        f'rx="{rx}"', f'fill="{fill}"'
    ]
    if opacity is not None:
        attrs.append(f'fill-opacity="{opacity}"')
    return f"<rect {' '.join(attrs)}/>"


def circle(cx, cy, r, fill, opacity=0.9):
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{fill}" fill-opacity="{opacity}"/>'


def svg(width, height, title, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="{escape(title)}"><rect width="100%" height="100%" fill="#fff"/>{body}</svg>'
    )


def write_chart(name, width, height, title, body):
    path = RESULTS / name
    path.write_text(svg(width, height, title, body), encoding="utf-8")


def scale(value, min_value, max_value, start, end):
    if max_value <= min_value:
        return start
    return start + (end - start) * (value - min_value) / (max_value - min_value)


def decimal(value, lang, digits=2):
    rendered = f"{value:.{digits}f}"
    return rendered.replace(".", ",") if lang == "es" else rendered


def chart_names(base, lang, mobile):
    return f"{base}{'-mobile' if mobile else ''}{'.es' if lang == 'es' else ''}.svg"


def localized(data, lang, en, es):
    value = es if lang == "es" else en
    return value.format(measuredAt=data["methodology"]["measuredAt"])


def render_failover(data, lang="en", mobile=False):
    row = data["experiments"]["brokerFailover"]["runs"][0]
    events = read_jsonl(ROOT / row["rawLog"])
    deliveries = [event for event in events if event.get("type") == "delivery"]
    kill_ms = row["killMs"]
    max_time = kill_ms + 15000
    visible = [event for event in deliveries if event["elapsedMs"] <= max_time]
    affected = set(row["affectedPartitions"])
    width = 430 if mobile else 920
    height = 440 if mobile else 390
    left = 58 if mobile else 70
    right = width - 24
    top = 96 if mobile else 92
    bottom = height - 78
    max_x = max_time / 1000
    max_y = max(1000, max(event["latencyMs"] for event in visible) * 1.08)

    if lang == "es":
        title = "El failover de un broker se paga en latencia de escritura"
        display_title = "Failover de broker en latencia" if mobile else title
        subtitle = f"Kafka 4.4.0 · medido {data['methodology']['measuredAt']} · Docker local, RF=3"
        labels = {"ok_other": "ack en otras particiones", "ok_affected": "ack en particiones afectadas", "failed": "fallida", "kill": "kill del broker"}
        note = "Una corrida; el timeout de entrega era 20s. Docker muestra forma, no SLOs." if mobile else "Una corrida real; el timeout de entrega era 20s. El entorno mide forma y orden de magnitud, no SLOs universales."
        source = "Fuente: results/raw/broker-failover-run1.jsonl"
    else:
        title = "A broker failover is paid as write latency"
        display_title = "Broker failover as write latency" if mobile else title
        subtitle = f"Kafka 4.4.0 · measured {data['methodology']['measuredAt']} · local Docker, RF=3"
        labels = {"ok_other": "ack on other partitions", "ok_affected": "ack on affected partitions", "failed": "failed", "kill": "broker kill"}
        note = "One real run; delivery timeout was 20s. Docker shows shape, not universal SLOs." if mobile else "One real run; delivery timeout was 20s. The environment measures shape and order of magnitude, not universal SLOs."
        source = "Source: results/raw/broker-failover-run1.jsonl"

    parts = [text(20, 34, display_title, size=18 if mobile else 21, fill=INK, weight=700), text(20, 58, subtitle)]
    for seconds in range(0, int(max_x) + 1, 2):
        x = scale(seconds, 0, max_x, left, right)
        parts.append(line(x, top, x, bottom))
        parts.append(text(x, bottom + 17, f"{seconds}s", size=10, anchor="middle"))
    y_ticks = [0, 1000, 5000, 10000, 15000, 20000]
    for tick in y_ticks:
        if tick > max_y:
            continue
        y = scale(tick, 0, max_y, bottom, top)
        parts.append(line(left, y, right, y))
        label = "0" if tick == 0 else f"{tick//1000}s"
        parts.append(text(left - 8, y + 4, label, size=10, anchor="end"))
    kill_x = scale(kill_ms / 1000, 0, max_x, left, right)
    parts.append(line(kill_x, top - 8, kill_x, bottom, RED, width=2, dash="5 4"))
    parts.append(text(min(kill_x + 6, right - 70), top - 12, labels["kill"], size=10, fill=RED, weight=600))

    for event in visible:
        x = scale(event["elapsedMs"] / 1000, 0, max_x, left, right)
        y = scale(event["latencyMs"], 0, max_y, bottom, top)
        if event["outcome"] != "ok":
            fill = RED
        elif event.get("partition") in affected:
            fill = ORANGE
        else:
            fill = LIGHT_BLUE
        parts.append(circle(round(x, 2), round(y, 2), 2.3 if mobile else 2.1, fill, opacity=0.78))

    legend_y = height - 48 if mobile else height - 46
    lx = 20
    for key, fill in (("ok_other", LIGHT_BLUE), ("ok_affected", ORANGE), ("failed", RED)):
        parts.append(circle(lx + 4, legend_y - 4, 4, fill))
        parts.append(text(lx + 13, legend_y, labels[key], size=10))
        lx += 126 if mobile else 185
        if mobile and key == "ok_affected":
            lx = 20
            legend_y += 18
    parts.append(text(20, height - 18, note, size=10 if mobile else 11))
    if not mobile:
        parts.append(text(width - 20, height - 18, source, size=9, anchor="end"))
    write_chart(chart_names("kafka-broker-failover", lang, mobile), width, height, title, "".join(parts))


def render_rebalance(data, lang="en", mobile=False):
    rows = {row["protocol"]: row for row in data["experiments"]["rebalance"]["runs"]}
    ordered = [rows["classic"], rows["consumer"]]
    width = 430 if mobile else 920
    height = 500 if mobile else 285
    if lang == "es":
        title = "KIP-848 revoca solo las particiones que se mueven"
        display_title = "Rebalance: qué se revoca" if mobile else title
        subtitle = f"Kafka 4.4.0 · cliente 2.12.2 · medido {data['methodology']['measuredAt']} · 2 rondas por protocolo"
        names = {"classic": "classic (eager)", "consumer": "consumer (KIP-848)"}
        revoked_title = "particiones revocadas"
        gap_title = "hueco medio de consumo del grupo tras revoke"
        note = "Hueco: mayor intervalo sin consumo entre los dos miembros establecidos en el segundo posterior al primer revoke; incluye la cadencia normal de poll."
    else:
        title = "KIP-848 revokes only the partitions that move"
        display_title = "Rebalance: what is revoked" if mobile else title
        subtitle = f"Kafka 4.4.0 · client 2.12.2 · measured {data['methodology']['measuredAt']} · 2 rounds per protocol"
        names = {"classic": "classic (eager)", "consumer": "consumer (KIP-848)"}
        revoked_title = "partitions revoked"
        gap_title = "mean group-wide consume gap after revoke"
        note = "Gap: longest interval with no consume events across the two established members in the 1s after first revoke; normal poll cadence is included."

    parts = [text(20, 34, display_title, size=18 if mobile else 21, fill=INK, weight=700), text(20, 58, subtitle)]

    def draw_panel(left, right, top, heading, value_key, maximum, unit, pct=False):
        parts.append(text(left, top - 12, heading, size=11 if mobile else 12, fill=INK, weight=700))
        bottom = top + 82
        ticks = [0, maximum / 2, maximum]
        for tick in ticks:
            x = scale(tick, 0, maximum, left, right)
            parts.append(line(x, top, x, bottom))
            label = f"{round(tick)}%" if pct else f"{round(tick)}{unit}"
            parts.append(text(x, bottom + 15, label, size=9, anchor="middle"))
        for index, row in enumerate(ordered):
            y = top + index * 39 + 4
            value = row[value_key] or 0
            if pct:
                value *= 100
            end = scale(value, 0, maximum, left, right)
            fill = BLUE if row["protocol"] == "consumer" else ORANGE
            parts.append(text(20, y + 16, names[row["protocol"]], size=10 if mobile else 11, fill=INK, weight=600))
            parts.append(rect(left, y, end - left, 20, fill))
            rendered = f"{decimal(value, lang, 0 if pct else 2)}%" if pct else f"{decimal(value, lang)}{unit}"
            parts.append(text(min(end + 7, right - 58), y + 15, rendered, size=10, fill=INK, weight=700))

    max_gap = max(row["meanPostRevokeGroupConsumeGapMs"] or 1 for row in ordered) * 1.18
    if mobile:
        draw_panel(126, width - 24, 112, revoked_title, "meanRevokedPartitionFraction", 100, "", pct=True)
        draw_panel(126, width - 24, 292, gap_title, "meanPostRevokeGroupConsumeGapMs", max_gap, "ms")
    else:
        draw_panel(142, 410, 112, revoked_title, "meanRevokedPartitionFraction", 100, "", pct=True)
        draw_panel(610, width - 34, 112, gap_title, "meanPostRevokeGroupConsumeGapMs", max_gap, "ms")
    if mobile:
        note_lines = textwrap.wrap(note, width=72)
        start_y = height - 19 - 17 * (len(note_lines) - 1)
        for index, note_line in enumerate(note_lines):
            parts.append(text(20, start_y + index * 17, note_line, size=10))
    else:
        parts.append(text(20, height - 18, note, size=11))
    write_chart(chart_names("kafka-rebalance-pause", lang, mobile), width, height, title, "".join(parts))

def render_reassignment(data, lang="en", mobile=False):
    rows = data["experiments"]["reassignment"]["runs"]
    width = 430 if mobile else 920
    height = 420 if mobile else 370
    left = 124 if mobile else 150
    right = width - 40
    top = 102
    row_h = 82 if mobile else 88
    bottom = top + row_h * len(rows) - 16
    max_x = max(row["p99LatencyDuringMs"] or 1 for row in rows) * 1.15
    if lang == "es":
        title = "Reasignar particiones se nota en el percentil 99"
        display_title = "Impacto de reasignar particiones" if mobile else title
        subtitle = f"Kafka 4.4.0 · medido {data['methodology']['measuredAt']} · escritura continua"
        before = "p99 antes"
        during = "p99 durante"
        duration = "duración"
        note = "RF=2 para poder mover réplicas; el throttle pedido en la segunda pasada fue 10 MB/s."
    else:
        title = "Partition reassignment shows up in p99 latency"
        display_title = "Partition reassignment impact" if mobile else title
        subtitle = f"Kafka 4.4.0 · measured {data['methodology']['measuredAt']} · continuous writes"
        before = "p99 before"
        during = "p99 during"
        duration = "duration"
        note = "RF=2 so replicas had somewhere to move; requested throttle in the second pass was 10 MB/s."

    parts = [text(20, 34, display_title, size=18 if mobile else 21, fill=INK, weight=700), text(20, 58, subtitle)]
    tick_step = max(100, int(max_x // 4 // 100 * 100) or 100)
    for tick in range(0, int(math.ceil(max_x)) + 1, tick_step):
        x = scale(tick, 0, max_x, left, right)
        parts.append(line(x, top, x, bottom))
        parts.append(text(x, bottom + 17, f"{tick}ms", size=10, anchor="middle"))
    for index, row in enumerate(rows):
        y = top + index * row_h + 8
        parts.append(text(20, y + 14, row["mode"], size=11 if mobile else 12, fill=INK, weight=600))
        before_end = scale(row["p99LatencyBeforeMs"] or 0, 0, max_x, left, right)
        during_end = scale(row["p99LatencyDuringMs"] or 0, 0, max_x, left, right)
        parts.append(rect(left, y, before_end - left, 14, LIGHT_BLUE))
        parts.append(rect(left, y + 18, during_end - left, 18, ORANGE))
        parts.append(text(left, y + 52, f"{before} {decimal(row['p99LatencyBeforeMs'] or 0, lang)}ms · {during} {decimal(row['p99LatencyDuringMs'] or 0, lang)}ms · {duration} {decimal((row['durationMs'] or 0)/1000, lang, 2)}s", size=10 if mobile else 11))
    legend_y = height - 42
    parts.append(rect(20, legend_y - 10, 12, 10, LIGHT_BLUE, rx=2))
    parts.append(text(38, legend_y, before, size=10))
    parts.append(rect(140 if mobile else 170, legend_y - 10, 12, 10, ORANGE, rx=2))
    parts.append(text(158 if mobile else 188, legend_y, during, size=10))
    parts.append(text(20, height - 17, note, size=10 if mobile else 11))
    write_chart(chart_names("kafka-reassignment-impact", lang, mobile), width, height, title, "".join(parts))


def main():
    data = load_data()
    for lang in ("en", "es"):
        for mobile in (False, True):
            if "brokerFailover" in data["experiments"]:
                render_failover(data, lang, mobile)
            if "rebalance" in data["experiments"]:
                render_rebalance(data, lang, mobile)
            if "reassignment" in data["experiments"]:
                render_reassignment(data, lang, mobile)
    print("charts rendered")


if __name__ == "__main__":
    main()
