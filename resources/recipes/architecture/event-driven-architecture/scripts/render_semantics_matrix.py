#!/usr/bin/env python3
"""Render the measured broker semantics matrix as desktop and mobile SVGs."""
import csv
import html
import json
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
YES = "#16794c"
YES_BG = "#eaf7f0"
CONDITIONAL = "#9a5b00"
CONDITIONAL_BG = "#fff5df"
NO = "#8f3d46"
NO_BG = "#fbeeee"

CAPABILITY_ES = {
    "fan-out to independent consumers": "fan-out a consumidores independientes",
    "ordering under parallel consumption": "orden bajo consumo paralelo",
    "replay after committed processing": "replay tras procesamiento confirmado",
    "duplicate or redelivery exposure": "exposición a duplicados o reentregas",
    "dead-lettering a poison event": "dead-lettering de un evento venenoso",
    "broker validates the event schema": "el broker valida el esquema del evento",
}

CELL_ES = {
    "yes — consumer groups": "sí — consumer groups",
    "yes — exchange bindings": "sí — bindings del exchange",
    "yes — rule targets": "sí — targets de la regla",
    "per key/partition only": "solo por clave/partición",
    "receipt order only; completion reorders": "orden de recepción; la finalización se reordena",
    "no ordering promise measured": "sin promesa de orden medida",
    "yes — retained log": "sí — log retenido",
    "no after ack": "no después del ack",
    "separate archive feature, not run": "archive aparte; no ejecutado",
    "yes before offset commit": "sí antes de confirmar el offset",
    "yes redelivered=true": "sí redelivered=true",
    "yes through SQS visibility timeout": "sí por visibility timeout de SQS",
    "consumer-implemented copy": "copia implementada por el consumer",
    "yes — DLX observed": "sí — DLX observado",
    "target-specific; not exercised": "depende del target; no ejercido",
    "no": "no",
}


def esc(value):
    return html.escape(str(value), quote=True)


def status(value):
    text = str(value).lower()
    if text.startswith("yes") or text.startswith("sí"):
        return "yes"
    if text == "no" or text.startswith("no "):
        return "no"
    return "conditional"


def colors(value):
    state = status(value)
    if state == "yes":
        return YES, YES_BG, "yes"
    if state == "no":
        return NO, NO_BG, "no"
    return CONDITIONAL, CONDITIONAL_BG, "conditional"


def translate_rows(rows, lang):
    if lang == "en":
        return rows
    return [
        {
            "capability": CAPABILITY_ES.get(row["capability"], row["capability"]),
            "Kafka": CELL_ES.get(row["Kafka"], row["Kafka"]),
            "RabbitMQ": CELL_ES.get(row["RabbitMQ"], row["RabbitMQ"]),
            "EventBridge": CELL_ES.get(row["EventBridge"], row["EventBridge"]),
        }
        for row in rows
    ]


def text(x, y, value, size=12, weight=400, fill=INK, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" font-family="Inter, Arial, sans-serif" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def render_desktop(rows, lang, run_date):
    width, height = 920, 520
    title = "Broker semantics measured in one run" if lang == "en" else "Semántica de brokers medida en una corrida"
    subtitle = (
        "Same fixed OrderPlaced batch through Kafka, RabbitMQ and EventBridge/SQS"
        if lang == "en"
        else "El mismo batch fijo de OrderPlaced en Kafka, RabbitMQ y EventBridge/SQS"
    )
    capability_label = "scenario" if lang == "en" else "escenario"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(32, 42, title, 24, 800),
        text(32, 66, subtitle, 14, 400, MUTED),
        text(40, 94, capability_label, 12.5, 700, MUTED),
    ]
    col_x = {"Kafka": 350, "RabbitMQ": 545, "EventBridge": 740}
    for broker, x in col_x.items():
        parts.append(text(x, 94, broker, 12.5, 700, MUTED, "middle"))
    parts.append('<line x1="32" y1="102" x2="888" y2="102" stroke="#d8e0ea"/>')

    row_y = 102
    row_h = 58
    for row in rows:
        center = row_y + row_h / 2
        wrapped_capability = textwrap.wrap(row["capability"], width=34)
        cap_start = center - (len(wrapped_capability) - 1) * 7
        for index, line in enumerate(wrapped_capability):
            parts.append(text(40, cap_start + index * 14 + 4, line, 12.5, 650, INK))
        for broker, x in col_x.items():
            value = row[broker]
            fg, bg, state = colors(value)
            parts.append(
                f'<rect x="{x - 88}" y="{row_y + 9}" width="176" height="40" rx="8" fill="{bg}"/>'
            )
            wrapped = textwrap.wrap(str(value), width=24)
            start = center - (len(wrapped) - 1) * 6
            for index, line in enumerate(wrapped[:2]):
                parts.append(text(x, start + index * 13 + 4, line, 12, 650, fg, "middle"))
        parts.append(f'<line x1="32" y1="{row_y + row_h}" x2="888" y2="{row_y + row_h}" stroke="{GRID}"/>')
        row_y += row_h

    footer = (
        f"Measured {run_date} · harness and JSON: resources/recipes/architecture/event-driven-architecture"
        if lang == "en"
        else f"Medido el {run_date} · harness y JSON: resources/recipes/architecture/event-driven-architecture"
    )
    parts.append(text(32, 496, footer, 11.5, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_mobile(rows, lang, run_date):
    width = 360
    row_h = 138
    height = 106 + row_h * len(rows) + 34
    title = "Measured broker semantics" if lang == "en" else "Semántica medida de brokers"
    subtitle = "Kafka · RabbitMQ · EventBridge/SQS"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(24, 38, title, 20, 800),
        text(24, 61, subtitle, 12.5, 400, MUTED),
    ]
    y = 82
    for row in rows:
        parts.append(f'<rect x="20" y="{y}" width="320" height="{row_h - 10}" rx="10" fill="#f7f9fc" stroke="{GRID}"/>')
        capability = textwrap.wrap(row["capability"], width=34)
        for index, line in enumerate(capability[:2]):
            parts.append(text(32, y + 20 + index * 15, line, 12.5, 750, INK))
        line_y = y + 47 if len(capability) == 1 else y + 34
        for broker in ["Kafka", "RabbitMQ", "EventBridge"]:
            value = row[broker]
            fg, _bg, _state = colors(value)
            wrapped = textwrap.wrap(f"{broker}: {value}", width=44)
            for line in wrapped[:2]:
                line_y += 16
                parts.append(text(32, line_y, line, 12.5, 600, fg))
        y += row_h
    footer = f"Measured {run_date}" if lang == "en" else f"Medido el {run_date}"
    parts.append(text(24, height - 14, footer, 11.5, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    matrix_data = json.loads((RESULTS / "semantics-matrix.json").read_text(encoding="utf-8"))
    rows = matrix_data["matrix"]
    run_date = matrix_data["methodology"]["runDate"]
    with (RESULTS / "semantics-matrix.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["capability", "Kafka", "RabbitMQ", "EventBridge"])
        writer.writeheader()
        writer.writerows(rows)
    for lang, suffix in [("en", ""), ("es", ".es")]:
        localized = translate_rows(rows, lang)
        (RESULTS / f"event-driven-architecture-semantics-matrix{suffix}.svg").write_text(
            render_desktop(localized, lang, run_date), encoding="utf-8"
        )
        (RESULTS / f"event-driven-architecture-semantics-matrix-mobile{suffix}.svg").write_text(
            render_mobile(localized, lang, run_date), encoding="utf-8"
        )
    print("rendered semantics matrix SVGs")


if __name__ == "__main__":
    main()
