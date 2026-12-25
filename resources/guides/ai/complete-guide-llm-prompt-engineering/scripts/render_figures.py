#!/usr/bin/env python3
"""Render localized SVG evidence charts from the measured prompt lab summary."""
from __future__ import annotations

import argparse
import html
import json
import math
import textwrap
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
FIGURES = ROOT / "figures"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d0d5dd"
FONT = "Inter,Arial,sans-serif"
MONO = "Consolas,Menlo,monospace"
TASK_COLORS = {
    "classification": "#175cd3",
    "extraction": "#12b76a",
    "arithmetic": "#f79009",
    "grounded_qa": "#6941c6",
    "injection": "#d92d20",
}
MODEL_COLORS = {
    "llama3.1:8b": "#175cd3",
    "qwen2.5:0.5b": "#12b76a",
    "deepseek-r1:7b": "#f79009",
}
MODEL_LABELS = {
    "llama3.1:8b": "Llama 3.1 8B",
    "qwen2.5:0.5b": "Qwen 2.5 0.5B",
    "deepseek-r1:7b": "DeepSeek R1 7B",
}
TASK_LABELS = {
    "en": {
        "classification": "classification",
        "extraction": "extraction",
        "arithmetic": "arithmetic",
        "grounded_qa": "grounded QA",
        "injection": "injection",
    },
    "es": {
        "classification": "clasificación",
        "extraction": "extracción",
        "arithmetic": "aritmética",
        "grounded_qa": "QA con contexto",
        "injection": "inyección",
    },
}
ARM_LABELS = {
    "zero_shot": "zero-shot",
    "contract": "contract",
    "fewshot_easy": "few-shot easy",
    "fewshot_boundary": "few-shot edge",
    "contract_repair": "repair",
    "direct": "direct",
    "cot": "CoT",
    "self_consistency": "self-consistency",
    "ungrounded": "no context",
    "grounded": "grounded",
    "grounded_escape": "escape hatch",
    "no_delimiters": "raw input",
    "xml_delimiters": "delimited",
}

ARM_LABELS_ES = {
    "zero_shot": "zero-shot",
    "contract": "contrato",
    "fewshot_easy": "few-shot fácil",
    "fewshot_boundary": "few-shot límite",
    "contract_repair": "reparación",
    "direct": "directo",
    "cot": "CoT",
    "self_consistency": "self-consistency",
    "ungrounded": "sin contexto",
    "grounded": "con contexto",
    "grounded_escape": "escape",
    "no_delimiters": "entrada cruda",
    "xml_delimiters": "delimitada",
}


def arm_label(arm: str, locale: str) -> str:
    return (ARM_LABELS_ES if locale == "es" else ARM_LABELS)[arm]

TASK_ORDER = ["classification", "extraction", "arithmetic", "grounded_qa", "injection"]
ARM_ORDER = {
    "classification": ["zero_shot", "contract", "fewshot_easy", "fewshot_boundary"],
    "extraction": ["zero_shot", "contract", "fewshot_boundary", "contract_repair"],
    "arithmetic": ["direct", "cot", "self_consistency"],
    "grounded_qa": ["ungrounded", "grounded", "grounded_escape"],
    "injection": ["no_delimiters", "xml_delimiters"],
}
FULL_MODELS = ["llama3.1:8b", "qwen2.5:0.5b"]
REASONING_MODELS = ["llama3.1:8b", "qwen2.5:0.5b", "deepseek-r1:7b"]

STRINGS = {
    "en": {
        "matrix_title": "Prompt interventions, measured",
        "matrix_sub": "Pass rate by task and arm · {models} local models · {date}",
        "cost_title": "What each intervention costs",
        "cost_sub": "Mean tokens per case versus pass rate · local Ollama run · {date}",
        "reasoning_title": "Reasoning advice changes with model class",
        "reasoning_sub": "Arithmetic pass rate and generated tokens · {date}",
        "contract_title": "Correct answers and usable contracts diverge",
        "contract_sub": "Exact scorer pass rate versus output-contract compliance · {date}",
        "contract_note": "Above the diagonal: correct but hard to parse. Below it: parseable but wrong. Exact overlaps are expected.",
        "latency_title": "Self-consistency multiplies wall-clock latency",
        "latency_sub": "Mean latency with p95 whisker for arithmetic arms · local Ollama run · {date}",
        "latency_note": "Local milliseconds depend on hardware and model warm-up; the durable signal is the within-model multiplier.",
        "latency_caveat": "Hardware-dependent; compare within each model.",
        "contract_x": "contract compliance",
        "contract_y": "scorer pass rate",
        "latency_x": "seconds per case",
        "all_tasks": "all tasks",
        "arith_only": "arithmetic only",
        "pass": "pass",
        "tokens": "mean tokens",
        "accuracy": "pass rate",
        "source": "Source: prompt-lab summary.json + raw-calls.jsonl · measured {date}",
        "mobile_task": "task",
        "model": "model",
        "no_data": "not run",
    },
    "es": {
        "matrix_title": "Intervenciones de prompt, medidas",
        "matrix_sub": "Tasa de acierto por tarea y brazo · {models} modelos locales · {date}",
        "cost_title": "Lo que cuesta cada intervención",
        "cost_sub": "Tokens medios por caso frente a tasa de acierto · corrida local Ollama · {date}",
        "reasoning_title": "El consejo de razonamiento cambia según el modelo",
        "reasoning_sub": "Tasa de acierto aritmético y tokens generados · {date}",
        "contract_title": "Acierto y contrato divergen",
        "contract_sub": "Tasa exacta del scorer frente a cumplimiento del contrato de salida · {date}",
        "contract_note": "Sobre la diagonal: correcto pero difícil de parsear. Debajo: parseable pero incorrecto. Hay solapes exactos.",
        "latency_title": "Self-consistency multiplica la latencia visible",
        "latency_sub": "Latencia media con marca p95 en los brazos aritméticos · corrida local Ollama · {date}",
        "latency_note": "Los milisegundos locales dependen del hardware y del calentamiento del modelo; la señal durable es el multiplicador dentro de cada modelo.",
        "latency_caveat": "Depende del hardware; compara dentro de cada modelo.",
        "contract_x": "cumplimiento del contrato",
        "contract_y": "tasa del scorer",
        "latency_x": "segundos por caso",
        "all_tasks": "todas las tareas",
        "arith_only": "solo aritmética",
        "pass": "acierto",
        "tokens": "tokens medios",
        "accuracy": "tasa de acierto",
        "source": "Fuente: summary.json + raw-calls.jsonl del laboratorio · medido el {date}",
        "mobile_task": "tarea",
        "model": "modelo",
        "no_data": "sin corrida",
    },
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def text(x: float, y: float, value: object, size: int, fill: str = INK, weight: int = 400,
         family: str = FONT, anchor: str = "start", rotate: float | None = None) -> str:
    transform = f' transform="rotate({rotate:.1f} {x:.1f} {y:.1f})"' if rotate is not None else ""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" fill="{fill}" '
        f'font-weight="{weight}" text-anchor="{anchor}"{transform}>{esc(value)}</text>'
    )


def rect(x: float, y: float, w: float, h: float, fill: str, stroke: str = "none", radius: float = 0,
         stroke_width: float = 1) -> str:
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{radius}" '
        f'fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}"/>'
    )


def line(x1: float, y1: float, x2: float, y2: float, stroke: str = GRID, width: float = 1) -> str:
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{width}"/>'


def circle(x: float, y: float, r: float, fill: str, stroke: str = "#ffffff", width: float = 1.5) -> str:
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>'


def svg_doc(width: int, height: int, title: str, aria: str, body: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(aria)}">'
        f'<title>{esc(title)}</title>' + "".join(body) + "</svg>"
    )


def score_color(rate: float | None) -> str:
    if rate is None:
        return "#f2f4f7"
    if rate < 0.5:
        # red -> amber
        t = rate / 0.5
        a = (254, 243, 242)
        b = (255, 250, 235)
    else:
        # amber -> green
        t = (rate - 0.5) / 0.5
        a = (255, 250, 235)
        b = (236, 253, 243)
    rgb = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return "#%02x%02x%02x" % rgb


def load_summary() -> tuple[dict[str, Any], dict[tuple[str, str, str], dict[str, Any]]]:
    data = json.loads((DATA / "summary.json").read_text(encoding="utf-8"))
    rows = {(r["model"], r["task"], r["arm"]): r for r in data["summary"]}
    return data, rows


def cell_label(task: str, arm: str, locale: str) -> str:
    return f"{TASK_LABELS[locale][task]} · {arm_label(arm, locale)}"


def render_matrix_desktop(data: dict[str, Any], rows: dict[tuple[str, str, str], dict[str, Any]], locale: str) -> str:
    s = STRINGS[locale]
    width, height = 1120, 360
    margin_l, top = 112, 124
    row_h, cell_w = 82, 55
    combos = [(task, arm) for task in TASK_ORDER for arm in ARM_ORDER[task]]
    out = [rect(0, 0, width, height, "#ffffff")]
    date = data["methodology"]["measuredAt"]
    out.append(text(24, 34, s["matrix_title"], 22, INK, 700))
    out.append(text(24, 57, s["matrix_sub"].format(models=len(FULL_MODELS), date=date), 12, MUTED))
    # Group headers
    x = margin_l
    for task in TASK_ORDER:
        width_task = len(ARM_ORDER[task]) * cell_w
        out.append(text(x + width_task / 2, 82, TASK_LABELS[locale][task], 11, TASK_COLORS[task], 700, FONT, "middle"))
        x += width_task
    for i, (task, arm) in enumerate(combos):
        cx = margin_l + i * cell_w + cell_w / 2
        out.append(text(cx, 113, arm_label(arm, locale), 8, MUTED, 500, FONT, "middle", -35))
    for row_i, model in enumerate(FULL_MODELS):
        y = top + row_i * row_h
        out.append(text(24, y + 38, MODEL_LABELS[model], 12, INK, 700))
        out.append(text(24, y + 56, model, 9, MUTED, 400, MONO))
        for i, (task, arm) in enumerate(combos):
            row = rows.get((model, task, arm))
            rate = row["pass_rate"] if row else None
            x = margin_l + i * cell_w
            out.append(rect(x, y, cell_w - 4, row_h - 14, score_color(rate), GRID, 5, 0.8))
            label = f"{rate:.0%}" if rate is not None else s["no_data"]
            out.append(text(x + (cell_w - 4) / 2, y + 39, label, 12, INK, 700, FONT, "middle"))
    y_footer = top + len(FULL_MODELS) * row_h + 26
    out.append(line(24, y_footer - 18, width - 24, y_footer - 18))
    out.append(text(24, y_footer + 4, s["source"].format(date=date), 10, MUTED))
    return svg_doc(width, height, s["matrix_title"], s["matrix_title"], out)


def render_matrix_mobile(data: dict[str, Any], rows: dict[tuple[str, str, str], dict[str, Any]], locale: str) -> str:
    s = STRINGS[locale]
    width, height = 430, 890
    margin, top = 14, 102
    label_w, col_w, row_h = 238, 82, 38
    out = [rect(0, 0, width, height, "#ffffff")]
    date = data["methodology"]["measuredAt"]
    out.append(text(margin, 30, s["matrix_title"], 17, INK, 700))
    out.append(text(margin, 51, s["matrix_sub"].format(models=len(FULL_MODELS), date=date), 9, MUTED))
    for j, model in enumerate(FULL_MODELS):
        out.append(text(margin + label_w + j * col_w + col_w / 2, 88, MODEL_LABELS[model].split()[0], 9, INK, 700, FONT, "middle"))
    y = top
    for task in TASK_ORDER:
        out.append(text(margin, y + 13, TASK_LABELS[locale][task], 10, TASK_COLORS[task], 700))
        y += 20
        for arm in ARM_ORDER[task]:
            out.append(text(margin + 8, y + 23, arm_label(arm, locale), 9, INK))
            for j, model in enumerate(FULL_MODELS):
                row = rows.get((model, task, arm))
                rate = row["pass_rate"] if row else None
                x = margin + label_w + j * col_w
                out.append(rect(x, y, col_w - 4, row_h - 6, score_color(rate), GRID, 4, 0.7))
                out.append(text(x + (col_w - 4) / 2, y + 21, f"{rate:.0%}" if rate is not None else "—", 10, INK, 700, FONT, "middle"))
            y += row_h
        y += 8
    out.append(line(margin, height - 34, width - margin, height - 34))
    out.append(text(margin, height - 15, s["source"].format(date=date), 8, MUTED))
    return svg_doc(width, height, s["matrix_title"], s["matrix_title"], out)


def nice_ticks(max_value: float) -> list[float]:
    if max_value <= 1000:
        step = 200
    elif max_value <= 3000:
        step = 500
    else:
        step = 1000
    top = math.ceil(max_value / step) * step
    return [float(v) for v in range(0, top + step, step)]


def scatter_panel(out: list[str], rows: dict[tuple[str, str, str], dict[str, Any]], model: str,
                  x0: float, y0: float, w: float, h: float, xmax: float, locale: str) -> None:
    s = STRINGS[locale]
    out.append(rect(x0, y0, w, h, "#f8fafc", GRID, 8, 1))
    for tick in [0, 0.25, 0.5, 0.75, 1.0]:
        y = y0 + h - tick * h
        out.append(line(x0, y, x0 + w, y, "#e4e7ec", 0.8))
        out.append(text(x0 - 8, y + 4, f"{tick:.0%}" if tick in {0, 1} else f"{tick:.2f}", 9, MUTED, 400, FONT, "end"))
    for tick in nice_ticks(xmax):
        x = x0 + (tick / xmax) * w
        out.append(line(x, y0, x, y0 + h, "#eef2f6", 0.8))
        out.append(text(x, y0 + h + 16, f"{tick:.0f}", 9, MUTED, 400, FONT, "middle"))
    points = [r for (m, _t, _a), r in rows.items() if m == model]
    for row in points:
        x = x0 + min(float(row["mean_total_tokens"]) / xmax, 1.0) * w
        y = y0 + h - float(row["pass_rate"]) * h
        color = TASK_COLORS[row["task"]]
        out.append(circle(x, y, 5 if row["task"] != "arithmetic" else 6, color))
        if row["arm"] in {"fewshot_boundary", "contract_repair", "self_consistency", "grounded_escape"}:
            label = arm_label(row["arm"], locale)
            if x + 10 + len(label) * 5 > x0 + w:
                out.append(text(x - 8, y - 7, label, 8, MUTED, 400, FONT, "end"))
            else:
                out.append(text(x + 7, y - 7, label, 8, MUTED))
    out.append(text(x0 + w - 10, y0 + 22, MODEL_LABELS[model], 12, INK, 700, FONT, "end"))
    out.append(text(x0 + w - 8, y0 + h + 34, s["tokens"], 10, MUTED, 400, FONT, "end"))
    out.append(text(x0 - 8, y0 - 10, s["accuracy"], 10, MUTED, 400, FONT, "end"))


def render_cost_desktop(data: dict[str, Any], rows: dict[tuple[str, str, str], dict[str, Any]], locale: str) -> str:
    s = STRINGS[locale]
    width, height = 1120, 500
    out = [rect(0, 0, width, height, "#ffffff")]
    date = data["methodology"]["measuredAt"]
    out.append(text(24, 34, s["cost_title"], 22, INK, 700))
    out.append(text(24, 57, s["cost_sub"].format(date=date), 12, MUTED))
    xmax = max(r["mean_total_tokens"] for (m, _t, _a), r in rows.items() if m in FULL_MODELS)
    scatter_panel(out, rows, FULL_MODELS[0], 78, 88, 465, 310, xmax, locale)
    scatter_panel(out, rows, FULL_MODELS[1], 610, 88, 465, 310, xmax, locale)
    x = 24
    for task in TASK_ORDER:
        out.append(circle(x + 5, 454, 5, TASK_COLORS[task], "none", 0))
        out.append(text(x + 15, 458, TASK_LABELS[locale][task], 10, MUTED))
        x += 122
    out.append(text(width - 24, height - 14, s["source"].format(date=date), 10, MUTED, 400, FONT, "end"))
    return svg_doc(width, height, s["cost_title"], s["cost_title"], out)


def render_cost_mobile(data: dict[str, Any], rows: dict[tuple[str, str, str], dict[str, Any]], locale: str) -> str:
    s = STRINGS[locale]
    width, height = 430, 820
    out = [rect(0, 0, width, height, "#ffffff")]
    date = data["methodology"]["measuredAt"]
    out.append(text(14, 30, s["cost_title"], 17, INK, 700))
    out.append(text(14, 51, s["cost_sub"].format(date=date), 9, MUTED))
    xmax = max(r["mean_total_tokens"] for (m, _t, _a), r in rows.items() if m in FULL_MODELS)
    scatter_panel(out, rows, FULL_MODELS[0], 58, 82, 340, 260, xmax, locale)
    scatter_panel(out, rows, FULL_MODELS[1], 58, 425, 340, 260, xmax, locale)
    x = 14
    for task in TASK_ORDER:
        out.append(circle(x + 5, 754, 4, TASK_COLORS[task], "none", 0))
        out.append(text(x + 13, 758, TASK_LABELS[locale][task], 8, MUTED))
        x += 78
    out.append(text(width - 14, height - 14, s["source"].format(date=date), 8, MUTED, 400, FONT, "end"))
    return svg_doc(width, height, s["cost_title"], s["cost_title"], out)


def grouped_bars(out: list[str], rows: dict[tuple[str, str, str], dict[str, Any]], metric: str,
                 x0: float, y0: float, w: float, h: float, locale: str, percent: bool) -> None:
    arms = ARM_ORDER["arithmetic"]
    group_w = w / len(arms)
    bar_w = min(42.0, group_w / (len(REASONING_MODELS) + 0.8))
    max_value = 1.0 if percent else max(
        rows[(m, "arithmetic", a)][metric] for m in REASONING_MODELS for a in arms if (m, "arithmetic", a) in rows
    )
    for i, arm in enumerate(arms):
        gx = x0 + i * group_w
        out.append(text(gx + group_w / 2, y0 + h + 18, arm_label(arm, locale), 10, INK, 700, FONT, "middle"))
        for j, model in enumerate(REASONING_MODELS):
            row = rows.get((model, "arithmetic", arm))
            if not row:
                continue
            value = row[metric]
            bh = (value / max_value) * (h - 18)
            x = gx + 8 + j * bar_w
            y = y0 + h - bh
            out.append(rect(x, y, bar_w - 5, bh, MODEL_COLORS[model], "none", 3, 0))
            label = f"{value:.0%}" if percent else f"{value:.0f}"
            out.append(text(x + (bar_w - 5) / 2, y - 5, label, 8, INK, 700, FONT, "middle"))


def render_reasoning_desktop(data: dict[str, Any], rows: dict[tuple[str, str, str], dict[str, Any]], locale: str) -> str:
    s = STRINGS[locale]
    width, height = 1120, 500
    out = [rect(0, 0, width, height, "#ffffff")]
    date = data["methodology"]["measuredAt"]
    out.append(text(24, 34, s["reasoning_title"], 22, INK, 700))
    out.append(text(24, 57, s["reasoning_sub"].format(date=date), 12, MUTED))
    out.append(text(70, 92, s["accuracy"], 11, MUTED, 700))
    out.append(text(610, 92, s["tokens"], 11, MUTED, 700))
    grouped_bars(out, rows, "pass_rate", 70, 105, 455, 285, locale, True)
    grouped_bars(out, rows, "mean_completion_tokens", 610, 105, 455, 285, locale, False)
    x = 24
    for model in REASONING_MODELS:
        out.append(rect(x, 444, 12, 10, MODEL_COLORS[model], "none", 2, 0))
        out.append(text(x + 18, 453, MODEL_LABELS[model], 10, MUTED))
        x += 170
    out.append(text(width - 24, height - 14, s["source"].format(date=date), 10, MUTED, 400, FONT, "end"))
    return svg_doc(width, height, s["reasoning_title"], s["reasoning_title"], out)


def render_reasoning_mobile(data: dict[str, Any], rows: dict[tuple[str, str, str], dict[str, Any]], locale: str) -> str:
    s = STRINGS[locale]
    width, height = 430, 780
    out = [rect(0, 0, width, height, "#ffffff")]
    date = data["methodology"]["measuredAt"]
    out.append(text(14, 30, s["reasoning_title"], 17, INK, 700))
    out.append(text(14, 51, s["reasoning_sub"].format(date=date), 9, MUTED))
    out.append(text(48, 86, s["accuracy"], 10, MUTED, 700))
    grouped_bars(out, rows, "pass_rate", 45, 98, 360, 245, locale, True)
    out.append(text(48, 405, s["tokens"], 10, MUTED, 700))
    grouped_bars(out, rows, "mean_completion_tokens", 45, 418, 360, 245, locale, False)
    x = 14
    for model in REASONING_MODELS:
        out.append(rect(x, 724, 10, 8, MODEL_COLORS[model], "none", 2, 0))
        out.append(text(x + 15, 732, MODEL_LABELS[model], 8, MUTED))
        x += 132
    out.append(text(width - 14, height - 14, s["source"].format(date=date), 8, MUTED, 400, FONT, "end"))
    return svg_doc(width, height, s["reasoning_title"], s["reasoning_title"], out)


def selected_contract_label(row: dict[str, Any], locale: str) -> str | None:
    model = row["model"]
    task = row["task"]
    arm = row["arm"]
    if model == "deepseek-r1:7b":
        return arm_label(arm, locale)
    if model == "llama3.1:8b" and task == "classification" and arm in {"zero_shot", "contract", "fewshot_boundary"}:
        return arm_label(arm, locale)
    if model == "qwen2.5:0.5b" and task == "extraction":
        if arm == "contract":
            return f"{arm_label('contract', locale)}/{arm_label('contract_repair', locale)}"
        if arm == "fewshot_boundary":
            return arm_label(arm, locale)
    return None


def contract_point_label(out: list[str], x: float, y: float, label: str, x_max: float) -> None:
    if x + 9 + len(label) * 5.2 > x_max:
        out.append(text(x - 8, y - 7, label, 8, MUTED, 600, FONT, "end"))
    else:
        out.append(text(x + 8, y - 7, label, 8, MUTED, 600))


def contract_panel(out: list[str], rows: dict[tuple[str, str, str], dict[str, Any]], model: str,
                   x0: float, y0: float, w: float, h: float, locale: str) -> None:
    s = STRINGS[locale]
    plot_x, plot_y = x0 + 42, y0 + 38
    plot_w, plot_h = w - 58, h - 76
    out.append(rect(x0, y0, w, h, "#f8fafc", GRID, 8, 1))
    out.append(text(x0 + 12, y0 + 20, MODEL_LABELS[model], 11, INK, 700))
    scope = s["arith_only"] if model == "deepseek-r1:7b" else s["all_tasks"]
    out.append(text(x0 + w - 10, y0 + 20, scope, 8, MUTED, 400, FONT, "end"))
    for tick in [0, 0.25, 0.5, 0.75, 1.0]:
        x = plot_x + tick * plot_w
        y = plot_y + plot_h - tick * plot_h
        out.append(line(x, plot_y, x, plot_y + plot_h, "#eef2f6", 0.8))
        out.append(line(plot_x, y, plot_x + plot_w, y, "#e4e7ec", 0.8))
        out.append(text(x, plot_y + plot_h + 14, f"{tick:.0%}" if tick in {0, 1} else f"{tick:.2f}", 8, MUTED, 400, FONT, "middle"))
        out.append(text(plot_x - 7, y + 3, f"{tick:.0%}" if tick in {0, 1} else f"{tick:.2f}", 8, MUTED, 400, FONT, "end"))
    out.append(
        f'<line x1="{plot_x:.1f}" y1="{plot_y + plot_h:.1f}" x2="{plot_x + plot_w:.1f}" y2="{plot_y:.1f}" '
        f'stroke="#98a2b3" stroke-width="1" stroke-dasharray="4 4"/>'
    )
    points = [r for (m, _task, _arm), r in rows.items() if m == model]
    for row in points:
        x = plot_x + float(row["contract_rate"]) * plot_w
        y = plot_y + plot_h - float(row["pass_rate"]) * plot_h
        color = TASK_COLORS[row["task"]]
        out.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.6" fill="{color}" fill-opacity="0.78" '
            f'stroke="#ffffff" stroke-width="1.2"/>'
        )
        label = selected_contract_label(row, locale)
        if label:
            contract_point_label(out, x, y, label, plot_x + plot_w)
    out.append(text(plot_x + plot_w / 2, y0 + h - 10, s["contract_x"], 9, MUTED, 400, FONT, "middle"))
    out.append(text(x0 + 12, plot_y + plot_h / 2, s["contract_y"], 9, MUTED, 400, FONT, "middle", -90))


def render_contract_desktop(data: dict[str, Any], rows: dict[tuple[str, str, str], dict[str, Any]], locale: str) -> str:
    s = STRINGS[locale]
    width, height = 1120, 500
    out = [rect(0, 0, width, height, "#ffffff")]
    date = data["methodology"]["measuredAt"]
    out.append(text(24, 34, s["contract_title"], 22, INK, 700))
    out.append(text(24, 57, s["contract_sub"].format(date=date), 12, MUTED))
    for x, model in zip([24, 392, 760], REASONING_MODELS):
        contract_panel(out, rows, model, x, 84, 320, 330, locale)
    x = 24
    for task in TASK_ORDER:
        out.append(circle(x + 5, 440, 5, TASK_COLORS[task], "none", 0))
        out.append(text(x + 15, 444, TASK_LABELS[locale][task], 10, MUTED))
        x += 122
    out.append(text(24, 470, s["contract_note"], 10, MUTED))
    out.append(text(width - 24, height - 12, s["source"].format(date=date), 10, MUTED, 400, FONT, "end"))
    return svg_doc(width, height, s["contract_title"], s["contract_title"], out)


def render_contract_mobile(data: dict[str, Any], rows: dict[tuple[str, str, str], dict[str, Any]], locale: str) -> str:
    s = STRINGS[locale]
    width, height = 430, 950
    out = [rect(0, 0, width, height, "#ffffff")]
    date = data["methodology"]["measuredAt"]
    out.append(text(14, 30, s["contract_title"], 16, INK, 700))
    out.append(text(14, 51, s["contract_sub"].format(date=date), 8.5, MUTED))
    for y, model in zip([84, 340, 596], REASONING_MODELS):
        contract_panel(out, rows, model, 14, y, 402, 230, locale)
    x = 14
    for task in TASK_ORDER:
        out.append(circle(x + 5, 858, 4, TASK_COLORS[task], "none", 0))
        out.append(text(x + 13, 862, TASK_LABELS[locale][task], 8, MUTED))
        x += 78
    for i, note_line in enumerate(textwrap.wrap(s["contract_note"], 68)):
        out.append(text(14, 888 + i * 13, note_line, 8, MUTED))
    out.append(text(width - 14, height - 12, s["source"].format(date=date), 8, MUTED, 400, FONT, "end"))
    return svg_doc(width, height, s["contract_title"], s["contract_title"], out)


def arithmetic_latency_entries(rows: dict[tuple[str, str, str], dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        rows[(model, "arithmetic", arm)]
        for model in REASONING_MODELS
        for arm in ARM_ORDER["arithmetic"]
        if (model, "arithmetic", arm) in rows
    ]


def latency_axis(out: list[str], x0: float, y0: float, w: float, rows_count: int, row_h: float,
                 xmax: float, ticks: list[float]) -> None:
    bottom = y0 + rows_count * row_h
    for tick in ticks:
        x = x0 + (tick / xmax) * w
        out.append(line(x, y0 - 8, x, bottom, "#eef2f6", 0.8))
        out.append(text(x, bottom + 17, f"{tick:.0f}s", 9, MUTED, 400, FONT, "middle"))


def latency_rows_render(out: list[str], rows: dict[tuple[str, str, str], dict[str, Any]], x0: float, y0: float,
                        w: float, row_h: float, locale: str, compact: bool) -> float:
    entries = arithmetic_latency_entries(rows)
    xmax = math.ceil(max(float(r["p95_latency_s"]) for r in entries) / 5) * 5
    ticks = [float(v) for v in range(0, int(xmax) + 1, 15 if compact else 10)]
    if ticks[-1] < xmax:
        ticks.append(float(xmax))
    latency_axis(out, x0, y0, w, len(entries), row_h, xmax, ticks)
    previous_model = None
    for i, row in enumerate(entries):
        y = y0 + i * row_h
        center = y + row_h / 2
        if row["model"] != previous_model:
            model_y = center - 10 if compact else center + 4
            out.append(text(14 if compact else 24, model_y, MODEL_LABELS[row["model"]], 10 if compact else 11, INK, 700))
            previous_model = row["model"]
        arm_y = center + 9 if compact else center + 4
        out.append(text(x0 - 10, arm_y, arm_label(row["arm"], locale), 9, MUTED, 400, FONT, "end"))
        mean = float(row["mean_latency_s"])
        p95 = float(row["p95_latency_s"])
        mean_x = x0 + (mean / xmax) * w
        p95_x = x0 + (p95 / xmax) * w
        bar_h = 14 if compact else 16
        out.append(rect(x0, center - bar_h / 2, max(mean_x - x0, 2), bar_h, MODEL_COLORS[row["model"]], "none", 4, 0))
        out.append(line(mean_x, center, p95_x, center, INK, 1.4))
        out.append(line(p95_x, center - 5, p95_x, center + 5, INK, 1.4))
        label = f"{mean:.1f}s · p95 {p95:.1f}s"
        if mean_x - x0 > 150:
            out.append(text(mean_x - 7, center + 3, label, 8, "#ffffff", 700, FONT, "end"))
        elif p95_x + 8 + len(label) * 4.7 < x0 + w:
            out.append(text(p95_x + 7, center + 3, label, 8, MUTED, 600))
        else:
            out.append(text(x0 + w - 4, center + 3, label, 8, MUTED, 600, FONT, "end"))
    return y0 + len(entries) * row_h


def render_latency_desktop(data: dict[str, Any], rows: dict[tuple[str, str, str], dict[str, Any]], locale: str) -> str:
    s = STRINGS[locale]
    width, height = 1120, 500
    out = [rect(0, 0, width, height, "#ffffff")]
    date = data["methodology"]["measuredAt"]
    out.append(text(24, 34, s["latency_title"], 22, INK, 700))
    out.append(text(24, 57, s["latency_sub"].format(date=date), 12, MUTED))
    bottom = latency_rows_render(out, rows, 210, 102, 820, 32, locale, False)
    out.append(text(620, bottom + 43, s["latency_x"], 10, MUTED, 400, FONT, "middle"))
    out.append(text(24, 462, s["latency_note"], 10, MUTED))
    out.append(text(width - 24, height - 12, s["source"].format(date=date), 10, MUTED, 400, FONT, "end"))
    return svg_doc(width, height, s["latency_title"], s["latency_title"], out)


def render_latency_mobile(data: dict[str, Any], rows: dict[tuple[str, str, str], dict[str, Any]], locale: str) -> str:
    s = STRINGS[locale]
    width, height = 430, 700
    out = [rect(0, 0, width, height, "#ffffff")]
    date = data["methodology"]["measuredAt"]
    out.append(text(14, 30, s["latency_title"], 16, INK, 700))
    out.append(text(14, 51, s["latency_sub"].format(date=date), 8.5, MUTED))
    bottom = latency_rows_render(out, rows, 112, 102, 285, 42, locale, True)
    out.append(text(254, bottom + 43, s["latency_x"], 9, MUTED, 400, FONT, "middle"))
    for i, note_line in enumerate(textwrap.wrap(s["latency_caveat"], 62)):
        out.append(text(14, bottom + 72 + i * 13, note_line, 8, MUTED))
    out.append(text(width - 14, height - 12, s["source"].format(date=date), 8, MUTED, 400, FONT, "end"))
    return svg_doc(width, height, s["latency_title"], s["latency_title"], out)


def write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default=str(FIGURES), help="output directory for generated SVGs")
    args = parser.parse_args()
    out_dir = Path(args.out)
    data, rows = load_summary()
    for locale in ["en", "es"]:
        suffix = "" if locale == "en" else ".es"
        write(out_dir / f"llm-prompt-technique-matrix{suffix}.svg", render_matrix_desktop(data, rows, locale))
        write(out_dir / f"llm-prompt-technique-matrix-mobile{suffix}.svg", render_matrix_mobile(data, rows, locale))
        write(out_dir / f"llm-prompt-cost-frontier{suffix}.svg", render_cost_desktop(data, rows, locale))
        write(out_dir / f"llm-prompt-cost-frontier-mobile{suffix}.svg", render_cost_mobile(data, rows, locale))
        write(out_dir / f"llm-prompt-reasoning-models{suffix}.svg", render_reasoning_desktop(data, rows, locale))
        write(out_dir / f"llm-prompt-reasoning-models-mobile{suffix}.svg", render_reasoning_mobile(data, rows, locale))
        write(out_dir / f"llm-prompt-contract-accuracy{suffix}.svg", render_contract_desktop(data, rows, locale))
        write(out_dir / f"llm-prompt-contract-accuracy-mobile{suffix}.svg", render_contract_mobile(data, rows, locale))
        write(out_dir / f"llm-prompt-latency-multiplier{suffix}.svg", render_latency_desktop(data, rows, locale))
        write(out_dir / f"llm-prompt-latency-multiplier-mobile{suffix}.svg", render_latency_mobile(data, rows, locale))
    print(f"rendered figures to {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
