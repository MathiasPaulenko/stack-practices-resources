#!/usr/bin/env python3
"""Render measured RabbitMQ/SQS timing traces as desktop and mobile SVGs."""
import html
import json
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
CARD = "#f7f9fc"
WORKER_ONE = "#2563eb"
WORKER_TWO = "#7c3aed"
SLOW = "#d97706"
SQS = "#0f766e"
WAIT = "#f59e0b"

LABELS = {
    "en": {
        "title": "Measured failure timing",
        "subtitle": "One instrumented run: RabbitMQ worker race and SQS visibility-timeout redelivery",
        "rabbit_title": "RabbitMQ: two workers, one queue",
        "rabbit_note": "Sequence 1 is deliberately slow; it was received first and finished last.",
        "completion": "completion order",
        "sqs_title": "SQS: visibility timeout redelivery",
        "sqs_note": "The same message returns after the one-second visibility timeout.",
        "publish": "publish",
        "receive1": "receive #1",
        "timeout": "timeout",
        "receive2": "receive #2",
        "same_message": "same message",
        "second_at": "second receive at",
        "footer": "Measured {date} · timings explain ordering, not throughput",
    },
    "es": {
        "title": "Timing de fallos medido",
        "subtitle": "Una corrida instrumentada: carrera de workers en RabbitMQ y reentrega por visibility timeout en SQS",
        "rabbit_title": "RabbitMQ: dos workers, una cola",
        "rabbit_note": "La secuencia 1 es lenta a propósito; se recibió primera y terminó última.",
        "completion": "orden de finalización",
        "sqs_title": "SQS: reentrega por visibility timeout",
        "sqs_note": "El mismo mensaje vuelve tras el visibility timeout de un segundo.",
        "publish": "publicación",
        "receive1": "recepción #1",
        "timeout": "timeout",
        "receive2": "recepción #2",
        "same_message": "mismo mensaje",
        "second_at": "segunda recepción a los",
        "footer": "Medido el {date} · los timings explican orden, no throughput",
    },
}


def esc(value):
    return html.escape(str(value), quote=True)


def text(x, y, value, size=12, weight=400, fill=INK, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" font-family="Inter, Arial, sans-serif" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def add_wrapped_text(parts, x, y, value, width_chars, size=12, weight=400, fill=INK, line_height=14):
    lines = textwrap.wrap(str(value), width=width_chars)
    for index, line in enumerate(lines):
        parts.append(text(x, y + index * line_height, line, size, weight, fill))
    return y + len(lines) * line_height


def fmt_ms(value, lang="en"):
    if value >= 1000:
        rendered = f"{value / 1000:.2f} s"
        return rendered.replace(".", ",") if lang == "es" else rendered
    return f"{value:.0f}ms"


def tick_step(max_ms):
    for step in [50, 100, 200, 250, 500, 1000]:
        if max_ms / step <= 5:
            return step
    return 2000


def scale_time(value, max_value, x, width):
    if max_value <= 0:
        return x
    return x + (value / max_value) * width


def axis(parts, x, y, width, max_ms, lang):
    step = tick_step(max_ms)
    value = 0
    while value <= max_ms + step * 0.2:
        tx = scale_time(value, max_ms, x, width)
        parts.append(f'<line x1="{tx:.1f}" y1="{y}" x2="{tx:.1f}" y2="{y + 5}" stroke="{MUTED}" stroke-width="1"/>')
        parts.append(text(tx, y + 18, fmt_ms(value, lang), 10.5, 400, MUTED, "middle"))
        value += step


def rabbit_panel(parts, trace, completion, x, y, width, height, chart_x, chart_w, lang, compact=False):
    labels = LABELS[lang]
    parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="12" fill="{CARD}" stroke="{GRID}"/>')
    parts.append(text(x + 16, y + 28, labels["rabbit_title"], 15 if compact else 17, 750))
    if compact:
        add_wrapped_text(parts, x + 16, y + 48, labels["rabbit_note"], 43, 11.5, 400, MUTED, 14)
    else:
        parts.append(text(x + 16, y + 48, labels["rabbit_note"], 12.5, 400, MUTED))

    max_ms = max(row["finishedAtMs"] for row in trace) * 1.08
    workers = sorted({row["worker"] for row in trace})
    lane_gap = 48 if compact else 52
    first_lane_y = y + (82 if compact else 78)
    bar_h = 22 if compact else 24
    lane_ys = {worker: first_lane_y + index * lane_gap for index, worker in enumerate(workers)}
    worker_colors = {workers[0]: WORKER_ONE, workers[-1]: WORKER_TWO}

    for worker, lane_y in lane_ys.items():
        parts.append(text(chart_x - 12, lane_y + bar_h / 2 + 4, worker, 11, 650, MUTED, "end"))
        parts.append(f'<line x1="{chart_x}" y1="{lane_y + bar_h / 2}" x2="{chart_x + chart_w}" y2="{lane_y + bar_h / 2}" stroke="{GRID}" stroke-width="1"/>')

    for row in sorted(trace, key=lambda item: item["startedAtMs"]):
        lane_y = lane_ys[row["worker"]]
        x1 = scale_time(row["startedAtMs"], max_ms, chart_x, chart_w)
        x2 = scale_time(row["finishedAtMs"], max_ms, chart_x, chart_w)
        color = SLOW if row["sequence"] == 1 else worker_colors[row["worker"]]
        parts.append(f'<rect x="{x1:.1f}" y="{lane_y}" width="{max(x2 - x1, 2):.1f}" height="{bar_h}" rx="5" fill="{color}"/>')
        label = f"s{row['sequence']}"
        if row["sequence"] == 1:
            label = f"{label} · {row['durationMs']:.0f}ms"
        if x2 - x1 >= 20:
            parts.append(text((x1 + x2) / 2, lane_y + bar_h / 2 + 4, label, 10.5, 700, "#ffffff", "middle"))
        else:
            parts.append(text(x2 + 4, lane_y + bar_h / 2 + 4, label, 10, 700, color))

    axis_y = first_lane_y + lane_gap + 42
    axis(parts, chart_x, axis_y, chart_w, max_ms, lang)
    completion_text = " → ".join(str(item) for item in completion)
    completion_y = y + height - (24 if compact else 22)
    parts.append(text(x + 16, completion_y, f"{labels['completion']}: {completion_text}", 12, 700, INK))


def sqs_panel(parts, timeline, receive_counts, x, y, width, height, chart_x, chart_w, lang, compact=False):
    labels = LABELS[lang]
    parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="12" fill="{CARD}" stroke="{GRID}"/>')
    parts.append(text(x + 16, y + 28, labels["sqs_title"], 15 if compact else 17, 750))
    if compact:
        add_wrapped_text(parts, x + 16, y + 48, labels["sqs_note"], 43, 11.5, 400, MUTED, 14)
    else:
        parts.append(text(x + 16, y + 48, labels["sqs_note"], 12.5, 400, MUTED))

    first = timeline["firstReceiveAtMs"]
    timeout_end = first + timeline["visibilityTimeoutMs"]
    second = timeline["secondReceiveAtMs"]
    max_ms = max(second * 1.08, timeout_end * 1.08)
    line_y = y + (100 if compact else 84)

    parts.append(f'<line x1="{chart_x}" y1="{line_y}" x2="{chart_x + chart_w}" y2="{line_y}" stroke="{GRID}" stroke-width="3" stroke-linecap="round"/>')
    wait_x1 = scale_time(first, max_ms, chart_x, chart_w)
    wait_x2 = scale_time(timeout_end, max_ms, chart_x, chart_w)
    parts.append(f'<rect x="{wait_x1:.1f}" y="{line_y - 13}" width="{max(wait_x2 - wait_x1, 2):.1f}" height="26" rx="6" fill="{WAIT}" opacity="0.28"/>')

    events = [
        (timeline["publishedAtMs"], labels["publish"], INK, -22),
        (first, labels["receive1"], SQS, 24),
        (timeout_end, labels["timeout"], WAIT, -22),
        (second, labels["receive2"], SQS, 24),
    ]
    for value, label, color, label_offset in events:
        ex = scale_time(value, max_ms, chart_x, chart_w)
        parts.append(f'<circle cx="{ex:.1f}" cy="{line_y}" r="6" fill="{color}"/>')
        parts.append(f'<line x1="{ex:.1f}" y1="{line_y}" x2="{ex:.1f}" y2="{line_y + label_offset}" stroke="{color}" stroke-width="1.2"/>')
        parts.append(text(ex, line_y + label_offset + (-6 if label_offset < 0 else 12), label, 10.5, 650, color, "middle"))

    axis_y = line_y + 38
    axis(parts, chart_x, axis_y, chart_w, max_ms, lang)
    counts = f"{receive_counts[0]}→{receive_counts[1]}"
    second = fmt_ms(timeline["secondReceiveAtMs"], lang)
    base_summary = f"{labels['same_message']}: {str(timeline['sameMessage']).lower()} · receiveCount {counts}"
    if compact:
        parts.append(text(x + 16, y + height - 40, base_summary, 12, 700, INK))
        parts.append(text(x + 16, y + height - 18, f"{labels['second_at']} {second}", 12, 700, INK))
    else:
        summary = f"{base_summary} · {labels['second_at']} {second}"
        parts.append(text(x + 16, y + height - 20, summary, 12, 700, INK))


def render_desktop(data, lang):
    width, height = 920, 560
    labels = LABELS[lang]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(32, 42, labels["title"], 24, 800),
        text(32, 66, labels["subtitle"], 13.5, 400, MUTED),
    ]
    rabbit = data["rabbitmqCompetition"]
    sqs = data["sqsRedelivery"]
    rabbit_panel(parts, rabbit["trace"], rabbit["completionSequences"], 32, 88, 856, 238, 172, 686, lang)
    sqs_panel(parts, sqs["timeline"], sqs["receiveCounts"], 32, 346, 856, 174, 172, 686, lang)
    parts.append(text(32, 544, labels["footer"].format(date=data["methodology"]["runDate"]), 11.5, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_mobile(data, lang):
    width, height = 360, 740
    labels = LABELS[lang]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(24, 36, labels["title"], 20, 800),
    ]
    add_wrapped_text(parts, 24, 56, labels["subtitle"], 49, 11.2, 400, MUTED, 14)
    rabbit = data["rabbitmqCompetition"]
    sqs = data["sqsRedelivery"]
    rabbit_panel(parts, rabbit["trace"], rabbit["completionSequences"], 20, 108, 320, 304, 94, 232, lang, compact=True)
    sqs_panel(parts, sqs["timeline"], sqs["receiveCounts"], 20, 432, 320, 258, 94, 232, lang, compact=True)
    add_wrapped_text(parts, 24, 714, labels["footer"].format(date=data["methodology"]["runDate"]), 52, 10.5, 400, MUTED, 13)
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    data = json.loads((RESULTS / "failure-timeline.json").read_text(encoding="utf-8"))
    for lang, suffix in [("en", ""), ("es", ".es")]:
        (RESULTS / f"event-driven-architecture-failure-timeline{suffix}.svg").write_text(
            render_desktop(data, lang), encoding="utf-8"
        )
        (RESULTS / f"event-driven-architecture-failure-timeline-mobile{suffix}.svg").write_text(
            render_mobile(data, lang), encoding="utf-8"
        )
    print("rendered failure timeline SVGs")


if __name__ == "__main__":
    main()
