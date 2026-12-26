"""Render the drill backlog evidence as lightweight SVG charts."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

COLORS = {
    "ink": "#172033",
    "muted": "#667085",
    "grid": "#d8dee9",
    "work": "#147d64",
    "visible": "#d97706",
    "retained": "#667085",
    "accent": "#2358d6",
    "bg": "#ffffff",
}

LABELS = {
    "en": {
        "title": "DLQ replay drill: work closes before Kafka retention does",
        "subtitle": "{backlog_count}-message backlog per broker · measured {date} · RabbitMQ 4.4.1, Kafka 4.4.0, LocalStack SQS 4.11.1",
        "top": "Unresolved operational work",
        "bottom": "Broker-visible records",
        "work": "unresolved / Kafka replay lag",
        "visible": "RabbitMQ + SQS visible depth",
        "retained": "Kafka retained records",
        "export_note": "export moves custody; it does not resolve work",
        "held_note": "{held_count} duplicate-risk message remains held",
        "retained_note": "Kafka still retains all {retained_final} records",
        "phases": {
            "detect": "detect",
            "inspect": "inspect",
            "export": "export",
            "canary": "canary",
            "batch_replay": "batch",
            "discard": "discard",
            "close": "close",
        },
    },
    "es": {
        "title": "Drill de replay DLQ: el trabajo cierra antes que la retención de Kafka",
        "subtitle": "Backlog de {backlog_count} mensajes por broker · medido el {date} · RabbitMQ 4.4.1, Kafka 4.4.0, LocalStack SQS 4.11.1",
        "top": "Trabajo operativo sin resolver",
        "bottom": "Registros visibles en el broker",
        "work": "sin resolver / lag de replay Kafka",
        "visible": "profundidad visible RabbitMQ + SQS",
        "retained": "registros retenidos en Kafka",
        "export_note": "exportar cambia la custodia; no resuelve el trabajo",
        "held_note": "queda {held_count} mensaje con riesgo de duplicado retenido",
        "retained_note": "Kafka sigue reteniendo los {retained_final} registros",
        "phases": {
            "detect": "detección",
            "inspect": "inspección",
            "export": "exportación",
            "canary": "canary",
            "batch_replay": "batch",
            "discard": "descarte",
            "close": "cierre",
        },
    },
}


def load_data():
    samples = [json.loads(line) for line in (RESULTS / "depth-samples.jsonl").read_text(encoding="utf-8").splitlines()]
    summary = json.loads((RESULTS / "run-summary.json").read_text(encoding="utf-8"))
    for sample in samples:
        if sample["rabbitmq_visible"] != sample["sqs_visible"]:
            raise ValueError("RabbitMQ and SQS visible depth diverged; the combined evidence line would be misleading")
        if sample["unresolved"] != sample["kafka_actionable_lag"]:
            raise ValueError("Unresolved work and Kafka replay lag diverged; the combined legend would be misleading")
    return samples, summary


def scale_points(samples, key, x_positions, y_for):
    return " ".join(f"{x_positions[i]:.1f},{y_for(sample[key]):.1f}" for i, sample in enumerate(samples))


def text(x, y, content, size=13, color=None, anchor="start", weight="400"):
    color = color or COLORS["ink"]
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}">{content}</text>'


def render_chart(samples, labels, mobile=False):
    width = 430 if mobile else 960
    height = 740 if mobile else 560
    left = 58 if mobile else 82
    right = 24 if mobile else 52
    top1 = 138 if mobile else 108
    panel_h = 176 if mobile else 145
    gap = 104 if mobile else 74
    top2 = top1 + panel_h + gap
    bottom = top2 + panel_h
    max_y = 6

    def x_positions():
        usable = width - left - right
        return [left + i * usable / (len(samples) - 1) for i in range(len(samples))]

    xs = x_positions()

    def y_for_factory(top):
        return lambda value: top + panel_h - (value / max_y) * (panel_h - 24)

    y1 = y_for_factory(top1)
    y2 = y_for_factory(top2)

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{labels["title"]}</title>',
        f'<desc id="desc">{labels["subtitle"]}</desc>',
        f'<rect width="100%" height="100%" fill="{COLORS["bg"]}"/>',
        '<style>text{font-family:Inter,ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}.small{letter-spacing:.01em}</style>',
    ]
    if mobile:
        title_parts = labels["title"].split(":", 1)
        subtitle_parts = labels["subtitle"].split(" · ")
        if len(title_parts) == 2:
            parts.append(text(24, 31, title_parts[0] + ":", 17, weight="650"))
            parts.append(text(24, 52, title_parts[1].strip(), 17, weight="650"))
        else:
            parts.append(text(24, 36, labels["title"], 17, weight="650"))
        if len(subtitle_parts) >= 3:
            parts.append(text(24, 73, " · ".join(subtitle_parts[:2]), 10.5, COLORS["muted"]))
            parts.append(text(24, 89, " · ".join(subtitle_parts[2:]), 10.5, COLORS["muted"]))
        else:
            parts.append(text(24, 73, labels["subtitle"], 10.5, COLORS["muted"]))
    else:
        parts.append(text(34, 36, labels["title"], 24, weight="650"))
        parts.append(text(34, 61, labels["subtitle"], 13, COLORS["muted"]))

    def grid(top, y_for):
        for value in range(0, max_y + 1, 2):
            y = y_for(value)
            parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="{COLORS["grid"]}" stroke-width="1"/>')
            parts.append(text(left - 10, y + 4, str(value), 11, COLORS["muted"], anchor="end"))

    def x_axis(top, y_for):
        base = y_for(0)
        for i, sample in enumerate(samples):
            phase = labels["phases"][sample["phase"]]
            parts.append(f'<line x1="{xs[i]:.1f}" y1="{base:.1f}" x2="{xs[i]:.1f}" y2="{base+5:.1f}" stroke="{COLORS["muted"]}"/>')
            parts.append(text(xs[i], base + 19, phase, 8.5 if mobile else 11, COLORS["muted"], anchor="middle"))

    def panel_title(y, value):
        parts.append(text(left, y - 18, value, 14, weight="650"))

    panel_title(top1, labels["top"])
    grid(top1, y1)
    x_axis(top1, y1)
    unresolved_points = scale_points(samples, "unresolved", xs, y1)
    parts.append(f'<polyline points="{unresolved_points}" fill="none" stroke="{COLORS["work"]}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
    for i, sample in enumerate(samples):
        parts.append(f'<circle cx="{xs[i]:.1f}" cy="{y1(sample["unresolved"]):.1f}" r="4" fill="{COLORS["work"]}"/>')

    export_x = xs[2]
    parts.append(f'<line x1="{export_x:.1f}" y1="{top1+8}" x2="{export_x:.1f}" y2="{top1+panel_h-8}" stroke="{COLORS["accent"]}" stroke-width="1.5" stroke-dasharray="4 4"/>')
    note_x = min(export_x + 8, width - (250 if mobile else 300))
    parts.append(text(note_x, top1 + 18, labels["export_note"], 9.2 if mobile else 11, COLORS["accent"]))

    panel_title(top2, labels["bottom"])
    grid(top2, y2)
    x_axis(top2, y2)
    visible_points = scale_points(samples, "rabbitmq_visible", xs, y2)
    retained_points = scale_points(samples, "kafka_retained", xs, y2)
    parts.append(f'<polyline points="{retained_points}" fill="none" stroke="{COLORS["retained"]}" stroke-width="3" stroke-linejoin="round" stroke-dasharray="7 5"/>')
    parts.append(f'<polyline points="{visible_points}" fill="none" stroke="{COLORS["visible"]}" stroke-width="3" stroke-linejoin="round" stroke-linecap="round"/>')
    for i, sample in enumerate(samples):
        parts.append(f'<circle cx="{xs[i]:.1f}" cy="{y2(sample["rabbitmq_visible"]):.1f}" r="4" fill="{COLORS["visible"]}"/>')
        parts.append(f'<circle cx="{xs[i]:.1f}" cy="{y2(sample["kafka_retained"]):.1f}" r="3.5" fill="{COLORS["retained"]}"/>')

    retained_y = y2(6) - 10
    parts.append(text(width - right - (220 if mobile else 240), retained_y, labels["retained_note"], 11, COLORS["retained"]))
    parts.append(text(width - right - (240 if mobile else 270), y2(1) - 30, labels["held_note"], 11, COLORS["visible"]))

    legend_y = height - (78 if mobile else 34)
    lx = 24 if mobile else 34
    legend_items = [
        (COLORS["work"], labels["work"]),
        (COLORS["visible"], labels["visible"]),
        (COLORS["retained"], labels["retained"]),
    ]
    for color, label in legend_items:
        parts.append(f'<line x1="{lx}" y1="{legend_y}" x2="{lx+28}" y2="{legend_y}" stroke="{color}" stroke-width="3"/>')
        parts.append(text(lx + 36, legend_y + 4, label, 10.5 if mobile else 11.5, COLORS["ink"]))
        if mobile:
            lx = 24
            legend_y += 21
        else:
            lx += 36 + int(len(label) * 6.6) + 24

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> None:
    samples, summary = load_data()
    label_values = {
        "date": summary["methodology"]["measuredAt"],
        "backlog_count": summary["fixture"]["messagesPerBroker"],
        "held_count": len(summary["execution"]["held"]),
        "retained_final": samples[-1]["kafka_retained"],
    }
    for lang in ("en", "es"):
        labels = dict(LABELS[lang])
        labels["subtitle"] = labels["subtitle"].format(**label_values)
        labels["held_note"] = labels["held_note"].format(**label_values)
        labels["retained_note"] = labels["retained_note"].format(**label_values)
        desktop = render_chart(samples, labels, mobile=False)
        mobile = render_chart(samples, labels, mobile=True)
        suffix = ".es" if lang == "es" else ""
        (RESULTS / f"dlq-runbook-depth-timeline{suffix}.svg").write_text(desktop, encoding="utf-8")
        (RESULTS / f"dlq-runbook-depth-timeline-mobile{suffix}.svg").write_text(mobile, encoding="utf-8")
    print("rendered 4 SVG evidence files")


if __name__ == "__main__":
    main()
