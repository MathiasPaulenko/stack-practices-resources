#!/usr/bin/env python3
"""Render deterministic SVG evidence assets from the weekly ops review fixture and coverage matrix."""

from __future__ import annotations

import argparse
import csv
import html
import json
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
FONT = "Inter,Arial,sans-serif"
INK = "#0f172a"
MUTED = "#64748b"
GRID = "#e2e8f0"
PANEL = "#f8fafc"
BLUE = "#2563eb"
GREEN = "#15803d"
GREEN_BG = "#dcfce7"
AMBER = "#b45309"
AMBER_BG = "#fef3c7"
RED = "#dc2626"
RED_BG = "#fee2e2"
SLATE_BG = "#e2e8f0"

STATUS_COLORS = {
    "yes": (GREEN, GREEN_BG),
    "partial": (AMBER, AMBER_BG),
    "no": ("#64748b", SLATE_BG),
}

STATUS_MARKS = {
    "yes": "✓",
    "partial": "P",
    "no": "×",
}

COVERAGE_COLUMNS = [
    ("google_sre", "Google SRE"),
    ("pagerduty_on_call", "PagerDuty"),
    ("cortex_opex", "Cortex"),
    ("stoa_reliability", "Stoa"),
    ("this_template", "This template"),
]

FIELD_LABELS = {
    "en": {
        "previous action item review": ["previous action review"],
        "incident/outage review": ["incident/outage review"],
        "recurring incident themes": ["recurring incident themes"],
        "paging events": ["paging events"],
        "non-paging signals": ["non-paging signals"],
        "unactionable alert decisions": ["unactionable alert", "decisions"],
        "monitoring changes and silences": ["monitoring changes", "and silences"],
        "planned production changes": ["planned production changes"],
        "SLO/error budget consequence": ["SLO/error budget", "consequence"],
        "on-call load and pain": ["on-call load + pain"],
        "cloud cost / efficiency": ["cloud cost / efficiency"],
        "owner, due date, and done means": ["owner + due date", "and done means"],
    },
    "es": {
        "previous action item review": ["revisión de acciones previas"],
        "incident/outage review": ["revisión de incidentes"],
        "recurring incident themes": ["patrones recurrentes"],
        "paging events": ["eventos de paging"],
        "non-paging signals": ["señales sin paging"],
        "unactionable alert decisions": ["decisiones sobre alertas", "no accionables"],
        "monitoring changes and silences": ["cambios y silencios", "de monitorización"],
        "planned production changes": ["cambios planificados"],
        "SLO/error budget consequence": ["consecuencia SLO", "error budget"],
        "on-call load and pain": ["carga y dolor de on-call"],
        "cloud cost / efficiency": ["coste cloud / eficiencia"],
        "owner, due date, and done means": ["owner, fecha y cierre", "verificable"],
    },
}

COPY = {
    "en": {
        "signals_title": "The fixture turns signals into decisions",
        "signals_subtitle": "Generated from week.example.json · synthetic week 2026-07-06 to 2026-07-12",
        "paging_title": "1. Paging noise",
        "paging_subtitle": "Pages by alert and actionability",
        "pages": "pages",
        "actionable": "actionable",
        "unactionable": "unactionable",
        "paging_decision": "Decision: remove worker CPU paging; use a business-hours ticket.",
        "budget_title": "2. Error budget remaining",
        "budget_subtitle": "Service budget against the 50% review floor",
        "floor": "50% floor",
        "budget_decision": "auth-service is below the review floor; nonessential deploys freeze only if it reaches 25%.",
        "cost_title": "3. Cloud cost movement",
        "cost_subtitle": "Week-over-week delta by category",
        "cost_total": "Total +$650 (+5.5%); data transfer is the driver.",
        "cost_driver": "Driver evidence: billing export egress raised transfer spend by $600.",
        "driver_title": "Cost driver",
        "driver_name": "S3 egress from billing export",
        "coverage_title": "What the canonical weekly reviews cover",
        "coverage_subtitle": "✓ standing field · P discussed, not standing · × absent · reviewed 2026-12-14",
        "coverage_footer": "Source: coverage-matrix.csv. Labels are presentation translations; the CSV keeps the canonical field identifiers.",
        "categories": {
            "Compute": "Compute",
            "Storage": "Storage",
            "Data transfer": "Data transfer",
            "Managed services": "Managed services",
        },
    },
    "es": {
        "signals_title": "El fixture convierte señales en decisiones",
        "signals_subtitle": "Generado desde week.example.json · semana sintética del 2026-07-06 al 2026-07-12",
        "paging_title": "1. Ruido de paging",
        "paging_subtitle": "Alertas por origen y accionabilidad",
        "pages": "alertas",
        "actionable": "accionables",
        "unactionable": "no accionables",
        "paging_decision": "Decisión: quitar el paging de worker CPU y usar un ticket en horario laboral.",
        "budget_title": "2. Error budget restante",
        "budget_subtitle": "Budget por servicio contra el suelo de revisión del 50%",
        "floor": "suelo 50%",
        "budget_decision": "auth-service está bajo el suelo de revisión; los despliegues no esenciales se congelan solo si llega al 25%.",
        "cost_title": "3. Movimiento del coste cloud",
        "cost_subtitle": "Delta semanal por categoría",
        "cost_total": "Total +$650 (+5,5%); transferencia de datos es el driver.",
        "cost_driver": "Evidencia del driver: el egress de billing export subió $600.",
        "driver_title": "Driver de coste",
        "driver_name": "egress de S3 desde billing export",
        "coverage_title": "Qué cubren las revisiones semanales canónicas",
        "coverage_subtitle": "✓ campo permanente · P tratado, no permanente · × ausente · revisado el 2026-12-14",
        "coverage_footer": "Fuente: coverage-matrix.csv. Las etiquetas son traducciones de presentación; el CSV conserva los identificadores canónicos.",
        "categories": {
            "Compute": "Cómputo",
            "Storage": "Almacenamiento",
            "Data transfer": "Transferencia de datos",
            "Managed services": "Servicios gestionados",
        },
    },
}


def esc(value: Any) -> str:
    return html.escape(str(value), quote=True)


def text(x: float, y: float, value: Any, size: float = 14, fill: str = INK, weight: int = 400, anchor: str = "start") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" '
        f'fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def multiline_text(x: float, y: float, lines: list[str], size: float, fill: str = INK, weight: int = 400, line_height: float | None = None) -> str:
    line_height = line_height or size * 1.25
    spans = []
    for index, line in enumerate(lines):
        dy = 0 if index == 0 else line_height
        spans.append(f'<tspan x="{x:.1f}" dy="{dy:.1f}">{esc(line)}</tspan>')
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" '
        f'fill="{fill}" font-weight="{weight}">{"".join(spans)}</text>'
    )


def wrap_words(value: str, max_chars: int) -> list[str]:
    words = value.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = word if not current else f"{current} {word}"
        if len(candidate) <= max_chars:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def rect(x: float, y: float, width: float, height: float, fill: str, rx: float = 0, stroke: str | None = None, opacity: float = 1) -> str:
    stroke_attr = f' stroke="{stroke}"' if stroke else ""
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}" rx="{rx}" fill="{fill}" opacity="{opacity}"{stroke_attr}/>'


def line(x1: float, y1: float, x2: float, y2: float, stroke: str = GRID, width: float = 1, dash: str | None = None) -> str:
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{width}"{dash_attr}/>'


def svg_document(width: int, height: int, body: list[str], aria_label: str) -> str:
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(aria_label)}">'
        + "".join(body)
        + "</svg>"
    )
    ET.fromstring(svg)
    return svg + "\n"


def panel(x: float, y: float, width: float, height: float) -> str:
    return rect(x, y, width, height, PANEL, rx=18, stroke=GRID)


def load_inputs() -> tuple[dict[str, Any], list[dict[str, str]]]:
    fixture = json.loads((ROOT / "week.example.json").read_text(encoding="utf-8"))
    with (ROOT / "coverage-matrix.csv").open(encoding="utf-8", newline="") as handle:
        coverage = list(csv.DictReader(handle))
    return fixture, coverage


def paging_rows(fixture: dict[str, Any]) -> list[dict[str, Any]]:
    return sorted(fixture["paging_events"], key=lambda item: (item["actionable"] != "No", -item["pages"]))


def render_paging_panel(fixture: dict[str, Any], copy: dict[str, Any], x: float, y: float, width: float, height: float, font_scale: float) -> list[str]:
    rows = paging_rows(fixture)
    total = sum(item["pages"] for item in rows)
    actionable = sum(item["pages"] for item in rows if item["actionable"] == "Yes")
    unactionable = total - actionable
    fs = font_scale
    pad = 24
    body = [panel(x, y, width, height)]
    body.append(text(x + pad, y + 34, copy["paging_title"], 18 * fs, weight=700))
    body.append(text(x + pad, y + 56, copy["paging_subtitle"], 12 * fs, fill=MUTED))

    stat_y = y + 90
    body.append(text(x + pad, stat_y, str(total), 30 * fs, weight=700))
    body.append(text(x + pad + 44 * fs, stat_y, copy["pages"], 13 * fs, fill=MUTED))
    body.append(text(x + width - pad, stat_y - 8, f"{actionable} {copy['actionable']}", 13 * fs, fill=BLUE, weight=700, anchor="end"))
    body.append(text(x + width - pad, stat_y + 12, f"{unactionable} {copy['unactionable']}", 13 * fs, fill=RED, weight=700, anchor="end"))

    bar_x = x + pad
    bar_y = y + 116
    bar_w = width - 2 * pad
    actionable_w = bar_w * actionable / total
    body.append(rect(bar_x, bar_y, actionable_w, 24, BLUE, rx=8))
    body.append(rect(bar_x + actionable_w, bar_y, bar_w - actionable_w, 24, RED, rx=8))
    body.append(text(bar_x + 8, bar_y + 17, f"{actionable}", 12 * fs, fill="#ffffff", weight=700))
    body.append(text(bar_x + bar_w - 8, bar_y + 17, f"{unactionable}", 12 * fs, fill="#ffffff", weight=700, anchor="end"))

    row_y = y + 164
    max_pages = max(item["pages"] for item in rows)
    compact_rows = width < 400
    label_w = 150 if compact_rows else (170 if width < 500 else 205)
    max_bar_w = width - 2 * pad - (36 if compact_rows else label_w + 42)
    row_gap = 52 if compact_rows else 44
    for index, item in enumerate(rows):
        yy = row_y + index * row_gap
        color = BLUE if item["actionable"] == "Yes" else RED
        body.append(text(x + pad, yy, item["alert"], 11.5 * fs if compact_rows else 12 * fs, weight=600))
        bw = max_bar_w * item["pages"] / max_pages
        if compact_rows:
            bar_x = x + pad
            bar_y = yy + 8
            value_x = bar_x + bw + 8
        else:
            bar_x = x + pad + label_w
            bar_y = yy - 12
            value_x = bar_x + bw + 8
        body.append(rect(bar_x, bar_y, bw, 15, color, rx=5))
        body.append(text(value_x, bar_y + 13, str(item["pages"]), 12 * fs, fill=color, weight=700))

    max_chars = max(34, int((width - 2 * pad) / (6.7 * fs)))
    decision_lines = wrap_words(copy["paging_decision"], max_chars)
    foot_y = y + height - len(decision_lines) * 15 * fs - 5
    body.append(multiline_text(x + pad, foot_y, decision_lines, 12 * fs, fill=MUTED, line_height=15 * fs))
    return body


def parse_pct(value: str) -> int:
    return int(value.rstrip("%"))


def render_budget_panel(fixture: dict[str, Any], copy: dict[str, Any], x: float, y: float, width: float, height: float, font_scale: float) -> list[str]:
    services = fixture["services"]
    floor = int(fixture["error_budget"]["target_min_pct"])
    fs = font_scale
    pad = 24
    body = [panel(x, y, width, height)]
    body.append(text(x + pad, y + 34, copy["budget_title"], 18 * fs, weight=700))
    compact_panel = width < 400
    if compact_panel:
        max_chars = max(28, int((width - 2 * pad) / (6.5 * fs)))
        subtitle_lines = wrap_words(copy["budget_subtitle"], max_chars)
        body.append(multiline_text(x + pad, y + 56, subtitle_lines, 12 * fs, fill=MUTED, line_height=14 * fs))
    else:
        body.append(text(x + pad, y + 56, copy["budget_subtitle"], 12 * fs, fill=MUTED))

    bar_x = x + pad + 8
    bar_w = width - 2 * pad - 28
    floor_x = bar_x + bar_w * floor / 100
    top = y + (116 if compact_panel else 102)
    floor_bottom = y + height - (90 if width < 400 else 52)
    body.append(line(floor_x, top - 18, floor_x, floor_bottom, stroke=AMBER, width=2, dash="5 4"))
    body.append(text(floor_x, top - 27, copy["floor"], 11 * fs, fill=AMBER, weight=700, anchor="middle"))

    for index, service in enumerate(services):
        yy = top + index * 70
        pct = parse_pct(service["error_budget_left"])
        color = RED if pct < floor else GREEN
        body.append(text(bar_x, yy, service["service"], 13 * fs, weight=700))
        body.append(text(bar_x + bar_w, yy, f"{pct}%", 13 * fs, fill=color, weight=700, anchor="end"))
        body.append(rect(bar_x, yy + 10, bar_w, 17, "#e5e7eb", rx=7))
        body.append(rect(bar_x, yy + 10, bar_w * pct / 100, 17, color, rx=7))
        body.append(text(bar_x, yy + 42, service["trend"], 11 * fs, fill=MUTED))

    max_chars = max(34, int((width - 2 * pad) / (6.4 * fs)))
    decision_lines = wrap_words(copy["budget_decision"], max_chars)
    foot_y = y + height - len(decision_lines) * 14 * fs - 4
    body.append(multiline_text(x + pad, foot_y, decision_lines, 11.5 * fs, fill=MUTED, line_height=14 * fs))
    return body


def render_cost_panel(fixture: dict[str, Any], copy: dict[str, Any], x: float, y: float, width: float, height: float, font_scale: float, compact: bool = False) -> list[str]:
    categories = fixture["cost_categories"]
    fs = font_scale
    pad = 24
    body = [panel(x, y, width, height)]
    body.append(text(x + pad, y + 34, copy["cost_title"], 18 * fs, weight=700))
    body.append(text(x + pad, y + 56, copy["cost_subtitle"], 12 * fs, fill=MUTED))

    deltas = [(item["category"], item["this_week"] - item["last_week"]) for item in categories]
    max_abs = max(abs(delta) for _, delta in deltas)
    compact_rows = compact and width < 400
    medium_rows = not compact and 400 <= width < 800
    zero_x = x + width * (0.55 if compact_rows else 0.68 if compact else 0.58 if medium_rows else 0.43)
    chart_half = width * (0.20 if compact_rows else 0.22 if compact else 0.24 if medium_rows else 0.23)
    label_x = x + pad
    row_start = y + (100 if compact else 96)
    row_gap = 50 if compact_rows else 48 if compact else 42

    line_end = row_start + row_gap * (len(deltas) - 1) + (30 if compact_rows else 18)
    body.append(line(zero_x, row_start - (4 if compact_rows else 18), zero_x, line_end, stroke="#94a3b8", width=1.5))
    for index, (category, delta) in enumerate(deltas):
        yy = row_start + index * row_gap
        label = copy["categories"].get(category, category)
        color = RED if delta > 0 else GREEN
        bar_len = chart_half * abs(delta) / max_abs
        if delta >= 0:
            bar_x = zero_x
            value_x = zero_x + bar_len + 8
            anchor = "start"
        else:
            bar_x = zero_x - bar_len
            value_x = bar_x - 8
            anchor = "end"
        if compact_rows:
            body.append(text(label_x, yy, label, 12.5 * fs, weight=600))
            bar_y = yy + 10
            value_y = bar_y + 14
        else:
            body.append(text(label_x, yy + 5, label, 12.5 * fs, weight=600))
            bar_y = yy - 8
            value_y = yy + 6
        body.append(rect(bar_x, bar_y, bar_len, 18, color, rx=6))
        sign = "+" if delta > 0 else "−"
        body.append(text(value_x, value_y, f"{sign}${abs(delta)}", 12 * fs, fill=color, weight=700, anchor=anchor))

    if not compact and width >= 800:
        transfer = next(item for item in categories if item["category"] == "Data transfer")
        transfer_delta_pct = round((transfer["this_week"] / transfer["last_week"] - 1) * 100)
        card_x = x + width * 0.72
        card_y = y + 90
        card_w = x + width - pad - card_x
        body.append(rect(card_x, card_y, card_w, 142, "#ffffff", rx=14, stroke=GRID))
        body.append(text(card_x + 16, card_y + 28, copy["driver_title"], 11.5 * fs, fill=MUTED, weight=700))
        body.append(text(card_x + 16, card_y + 66, f"+{transfer_delta_pct}%", 29 * fs, fill=RED, weight=700))
        body.append(text(card_x + 16, card_y + 91, copy["driver_name"], 11.5 * fs, fill=INK, weight=600))
        body.append(text(card_x + 16, card_y + 116, f"$1 500 → $2 100", 11.5 * fs, fill=MUTED))

    max_chars = max(34, int((width - 2 * pad) / (6.5 * fs)))
    total_lines = wrap_words(copy["cost_total"], max_chars)
    driver_lines = wrap_words(copy["cost_driver"], max_chars)
    footer_y = y + height - (len(total_lines) + len(driver_lines)) * 15 * fs - 8
    body.append(multiline_text(x + pad, footer_y, total_lines, 13 * fs, fill=INK, weight=700, line_height=15 * fs))
    driver_y = footer_y + len(total_lines) * 15 * fs + 5
    body.append(multiline_text(x + pad, driver_y, driver_lines, 11.5 * fs, fill=MUTED, line_height=14 * fs))
    return body


def render_signals(fixture: dict[str, Any], lang: str, mobile: bool) -> str:
    copy = COPY[lang]
    if mobile:
        width = 360
        margin = 16
        panel_width = width - 2 * margin
        font_scale = 1.08
        title_lines = wrap_words(copy["signals_title"], 34)
        subtitle_lines = wrap_words(copy["signals_subtitle"], 54)
        paging_h = 390
        budget_h = 390
        cost_h = 400
        title_line_height = 23
        subtitle_line_height = 15
        subtitle_y = 34 + len(title_lines) * title_line_height + 5
        paging_y = subtitle_y + len(subtitle_lines) * subtitle_line_height + 10
        budget_y = paging_y + paging_h + 20
        cost_y = budget_y + budget_h + 20
        height = int(cost_y + cost_h + 18)
        body = [rect(0, 0, width, height, "#ffffff")]
        body.append(multiline_text(20, 34, title_lines, 18.5, weight=700, line_height=title_line_height))
        body.append(multiline_text(20, subtitle_y, subtitle_lines, 11.5, fill=MUTED, line_height=subtitle_line_height))
        body.extend(render_paging_panel(fixture, copy, margin, paging_y, panel_width, paging_h, font_scale))
        body.extend(render_budget_panel(fixture, copy, margin, budget_y, panel_width, budget_h, font_scale))
        body.extend(render_cost_panel(fixture, copy, margin, cost_y, panel_width, cost_h, font_scale, compact=True))
    else:
        width, height = 980, 790
        body = [rect(0, 0, width, height, "#ffffff")]
        body.append(text(24, 40, copy["signals_title"], 23, weight=700))
        body.append(text(24, 64, copy["signals_subtitle"], 12.5, fill=MUTED))
        body.extend(render_paging_panel(fixture, copy, 24, 90, 452, 330, 1.0))
        body.extend(render_budget_panel(fixture, copy, 500, 90, 456, 330, 1.0))
        body.extend(render_cost_panel(fixture, copy, 24, 444, 932, 310, 1.0))
    return svg_document(width, height, body, copy["signals_title"])


def render_signals_tablet(fixture: dict[str, Any], lang: str) -> str:
    copy = COPY[lang]
    width, height = 700, 1132
    body = [rect(0, 0, width, height, "#ffffff")]
    body.append(text(24, 40, copy["signals_title"], 23, weight=700))
    body.append(text(24, 64, copy["signals_subtitle"], 12.5, fill=MUTED))
    body.extend(render_paging_panel(fixture, copy, 20, 90, 660, 330, 1.0))
    body.extend(render_budget_panel(fixture, copy, 20, 444, 660, 330, 1.0))
    body.extend(render_cost_panel(fixture, copy, 20, 798, 660, 310, 1.0))
    return svg_document(width, height, body, copy["signals_title"])


def coverage_status_rows(coverage: list[dict[str, str]]) -> list[tuple[str, list[str]]]:
    rows = []
    for row in coverage:
        rows.append((row["field"], [row[key] for key, _ in COVERAGE_COLUMNS]))
    return rows


def render_cell(cx: float, cy: float, status: str, scale: float) -> str:
    color, background = STATUS_COLORS[status]
    radius = 13 * scale
    return (
        f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{radius:.1f}" fill="{background}" stroke="{color}" stroke-width="1.5"/>'
        + text(cx, cy + 5.2 * scale, STATUS_MARKS[status], 16 * scale, fill=color, weight=700, anchor="middle")
    )


def render_coverage(coverage: list[dict[str, str]], lang: str, mobile: bool) -> str:
    copy = COPY[lang]
    labels = FIELD_LABELS[lang]
    rows = coverage_status_rows(coverage)

    if mobile:
        width = 360
        title_lines = wrap_words(copy["coverage_title"], 32)
        subtitle_lines = wrap_words(copy["coverage_subtitle"], 50)
        title_line_height = 23
        subtitle_line_height = 15
        subtitle_y = 34 + len(title_lines) * title_line_height + 5
        header_y = subtitle_y + len(subtitle_lines) * subtitle_line_height + 28
        left_w = 142
        col_w = 34
        start_x = 16 + left_w + 8
        centers = [start_x + col_w * index + col_w / 2 for index in range(5)]
        column_labels = ["SRE", "PD", "Cortex", "Stoa", "This"]
        if lang == "es":
            column_labels[-1] = "Esta"
        row_y0 = header_y + 44
        row_h = 66
        legend_y = row_y0 + len(rows) * row_h + 36
        footer_y = legend_y + 28
        footer_lines = wrap_words(copy["coverage_footer"], 50)
        height = int(footer_y + len(footer_lines) * 15 + 16)

        body = [rect(0, 0, width, height, "#ffffff")]
        body.append(multiline_text(20, 34, title_lines, 18.5, weight=700, line_height=title_line_height))
        body.append(multiline_text(20, subtitle_y, subtitle_lines, 11.5, fill=MUTED, line_height=subtitle_line_height))
        for center, label in zip(centers, column_labels):
            body.append(text(center, header_y, label, 9.5, weight=700, anchor="middle"))
        body.append(rect(start_x + col_w * 4 + 2, header_y + 12, col_w - 4, len(rows) * row_h + 8, "#eff6ff", rx=10, stroke="#bfdbfe"))
        for row_index, (field, statuses) in enumerate(rows):
            yy = row_y0 + row_index * row_h
            if row_index % 2 == 0:
                body.append(rect(14, yy - 30, 332, row_h - 4, "#f8fafc", rx=9))
            field_lines = wrap_words(" ".join(labels[field]), 22)
            if len(field_lines) == 1:
                label_y = yy + 5
            elif len(field_lines) == 2:
                label_y = yy - 4
            else:
                label_y = yy - 13
            body.append(multiline_text(22, label_y, field_lines, 11.5, weight=600, line_height=14))
            for center, status in zip(centers, statuses):
                body.append(render_cell(center, yy, status, 0.78))
        if lang == "es":
            legend = [("✓ sí", 20), ("P parcial", 100), ("× no", 210)]
        else:
            legend = [("✓ yes", 20), ("P partial", 100), ("× no", 210)]
        for label, x_pos in legend:
            color = GREEN if label.startswith("✓") else AMBER if label.startswith("P") else "#64748b"
            body.append(text(x_pos, legend_y, label, 11, fill=color, weight=700))
        body.append(multiline_text(20, footer_y, footer_lines, 10.5, fill=MUTED, line_height=14))
    else:
        width, height = 980, 735
        body = [rect(0, 0, width, height, "#ffffff")]
        body.append(text(24, 40, copy["coverage_title"], 23, weight=700))
        body.append(text(24, 64, copy["coverage_subtitle"], 12.5, fill=MUTED))
        left_w = 360
        col_w = 112
        start_x = left_w + 20
        centers = [start_x + col_w * index + col_w / 2 for index in range(5)]
        header_y = 112
        column_labels = [label for _, label in COVERAGE_COLUMNS]
        if lang == "es":
            column_labels[-1] = "Esta plantilla" if col_w >= 100 else "Esta"
        for center, label in zip(centers, column_labels):
            body.append(text(center, header_y, label, 11.5, weight=700, anchor="middle"))
        body.append(rect(start_x + col_w * 4 + 6, 126, col_w - 12, 510, "#eff6ff", rx=12, stroke="#bfdbfe"))
        row_y0 = 158
        row_h = 40
        for row_index, (field, statuses) in enumerate(rows):
            yy = row_y0 + row_index * row_h
            if row_index % 2 == 0:
                body.append(rect(22, yy - 23, 924, row_h - 3, "#f8fafc", rx=8))
            body.append(text(32, yy + 5, labels[field][0], 12.5, weight=600))
            for center, status in zip(centers, statuses):
                body.append(render_cell(center, yy, status, 0.9))
        legend_y = 674
        body.append(text(32, legend_y, "✓ yes", 13, fill=GREEN, weight=700))
        body.append(text(120, legend_y, "P partial", 13, fill=AMBER, weight=700))
        body.append(text(230, legend_y, "× no", 13, fill="#64748b", weight=700))
        body.append(text(32, 708, copy["coverage_footer"], 11.5, fill=MUTED))
    return svg_document(width, height, body, copy["coverage_title"])


def render_coverage_tablet(coverage: list[dict[str, str]], lang: str) -> str:
    copy = COPY[lang]
    labels = FIELD_LABELS[lang]
    rows = coverage_status_rows(coverage)
    width = 700
    left_w = 250
    col_w = 76
    start_x = 20 + left_w + 10
    centers = [start_x + col_w * index + col_w / 2 for index in range(5)]
    header_y = 112
    row_y0 = 156
    row_h = 44
    legend_y = row_y0 + len(rows) * row_h + 34
    footer_y = legend_y + 28
    footer_lines = wrap_words(copy["coverage_footer"], 100)
    height = int(footer_y + len(footer_lines) * 15 + 14)

    body = [rect(0, 0, width, height, "#ffffff")]
    body.append(text(24, 40, copy["coverage_title"], 23, weight=700))
    body.append(text(24, 64, copy["coverage_subtitle"], 12, fill=MUTED))
    column_labels = [label for _, label in COVERAGE_COLUMNS]
    if lang == "es":
        column_labels[-1] = "Esta plantilla" if col_w >= 100 else "Esta"
    for center, label in zip(centers, column_labels):
        body.append(text(center, header_y, label, 10.5, weight=700, anchor="middle"))
    body.append(rect(start_x + col_w * 4 + 4, header_y + 14, col_w - 8, len(rows) * row_h + 8, "#eff6ff", rx=12, stroke="#bfdbfe"))
    for row_index, (field, statuses) in enumerate(rows):
        yy = row_y0 + row_index * row_h
        if row_index % 2 == 0:
            body.append(rect(18, yy - 24, 664, row_h - 3, "#f8fafc", rx=8))
        field_lines = wrap_words(" ".join(labels[field]), 34)
        label_y = yy + 5 if len(field_lines) == 1 else yy - 4
        body.append(multiline_text(28, label_y, field_lines, 12, weight=600, line_height=15))
        for center, status in zip(centers, statuses):
            body.append(render_cell(center, yy, status, 0.85))
    body.append(text(32, legend_y, "✓ yes" if lang == "en" else "✓ sí", 12.5, fill=GREEN, weight=700))
    body.append(text(125, legend_y, "P partial" if lang == "en" else "P parcial", 12.5, fill=AMBER, weight=700))
    body.append(text(240, legend_y, "× no", 12.5, fill="#64748b", weight=700))
    body.append(multiline_text(32, footer_y, footer_lines, 11, fill=MUTED, line_height=15))
    return svg_document(width, height, body, copy["coverage_title"])


def output_names() -> list[str]:
    names = []
    for base in ("weekly-ops-review-signals", "weekly-ops-coverage-matrix"):
        for lang_suffix in ("", ".es"):
            names.append(f"{base}{lang_suffix}.svg")
            names.append(f"{base}-tablet{lang_suffix}.svg")
            names.append(f"{base}-mobile{lang_suffix}.svg")
    return names


def render_all(output_dir: Path) -> list[Path]:
    fixture, coverage = load_inputs()
    output_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for lang in ("en", "es"):
        lang_suffix = "" if lang == "en" else ".es"
        for variant, variant_suffix in (("desktop", ""), ("tablet", "-tablet"), ("mobile", "-mobile")):
            signal_path = output_dir / f"weekly-ops-review-signals{variant_suffix}{lang_suffix}.svg"
            if variant == "tablet":
                signal_svg = render_signals_tablet(fixture, lang)
                coverage_svg = render_coverage_tablet(coverage, lang)
            else:
                mobile = variant == "mobile"
                signal_svg = render_signals(fixture, lang, mobile)
                coverage_svg = render_coverage(coverage, lang, mobile)
            signal_path.write_text(signal_svg, encoding="utf-8")
            written.append(signal_path)
            coverage_path = output_dir / f"weekly-ops-coverage-matrix{variant_suffix}{lang_suffix}.svg"
            coverage_path.write_text(coverage_svg, encoding="utf-8")
            written.append(coverage_path)
    return written


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "evidence")
    args = parser.parse_args()
    written = render_all(args.output_dir)
    print(f"rendered {len(written)} SVG evidence assets in {args.output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
