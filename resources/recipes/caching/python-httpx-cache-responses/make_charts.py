"""Generate localized request-flow SVGs from the canonical cache measurements."""

from __future__ import annotations

import json
import math
import textwrap
from html import escape
from pathlib import Path

ROOT = Path(__file__).parent
OUTPUT_DIR = ROOT / "outputs"

COLORS = {
    "ink": "#172033",
    "muted": "#5f6b7a",
    "grid": "#dbe2ea",
    "panel": "#f8fafc",
    "origin": "#2563eb",
    "origin_bg": "#eff6ff",
    "cache": "#059669",
    "cache_bg": "#ecfdf5",
    "conditional": "#0891b2",
    "conditional_bg": "#ecfeff",
    "stale": "#ea580c",
    "stale_bg": "#fff7ed",
    "post": "#7c3aed",
}

TEXT = {
    "en": {
        "title": "Where each response came from",
        "subtitle": "Request-level evidence from one controlled run: same origin, same RFC-mode clients, no external network.",
        "legend_origin": "origin contact",
        "legend_cache": "cache reuse",
        "legend_conditional": "conditional revalidation",
        "legend_stale": "stale reuse risk",
        "section_a": "Three measured RFC behaviors",
        "fresh_label": "Fresh max-age",
        "etag_label": "Expired ETag",
        "nostore_label": "no-store",
        "fresh_takeaway": "One origin request total; the second response never crosses the network boundary.",
        "etag_takeaway": "The second request still reaches the origin, but sends If-None-Match: {etag}; the 304 carries {revalidation_bytes} body bytes while the client reuses {body_bytes} bytes.",
        "nostore_takeaway": "Both responses come from the origin: {origin_requests} requests, no reusable entry.",
        "section_b": "After POST /item — the decisive divergence",
        "hishel_note": "RFC invalidation: the next GET is fetched again.",
        "httpx_stale_note": "old cached GET",
        "httpx_fresh_note": "the next GET is fetched again",
        "cache_hit": "cache hit",
        "origin_200": "origin 200",
        "origin_304": "origin 304",
        "no_origin": "no origin contact",
        "bytes_short": "{bytes} B",
        "body_bytes": "{bytes} body bytes",
        "footer": "Source: cache_lab.py and request-level JSONL, measured {date}. Order is causal sequence, not elapsed time.",
    },
    "es": {
        "title": "De dónde salió realmente cada respuesta",
        "subtitle": "Evidencia a nivel de request de una corrida controlada: mismo origen, mismos clientes en modo RFC, sin red externa.",
        "legend_origin": "contacto con origen",
        "legend_cache": "reuso de caché",
        "legend_conditional": "revalidación condicional",
        "legend_stale": "riesgo de reuso viejo",
        "section_a": "Tres comportamientos RFC medidos",
        "fresh_label": "max-age fresco",
        "etag_label": "ETag expirado",
        "nostore_label": "no-store",
        "fresh_takeaway": "Una sola request al origen; la segunda respuesta nunca cruza la frontera de red.",
        "etag_takeaway": "La segunda request sí llega al origen, pero envía If-None-Match: {etag}; el 304 lleva {revalidation_bytes} bytes de body y el cliente reutiliza {body_bytes} bytes.",
        "nostore_takeaway": "Ambas respuestas vienen del origen: {origin_requests} requests, sin entrada reutilizable.",
        "section_b": "Después de POST /item — la divergencia decisiva",
        "hishel_note": "Invalidación RFC: el siguiente GET se vuelve a pedir.",
        "httpx_stale_note": "GET viejo servido desde caché",
        "httpx_fresh_note": "el siguiente GET se vuelve a pedir",
        "cache_hit": "acierto de caché",
        "origin_200": "origen 200",
        "origin_304": "origen 304",
        "no_origin": "sin contacto al origen",
        "bytes_short": "{bytes} B",
        "body_bytes": "{bytes} bytes de body",
        "footer": "Fuente: cache_lab.py y JSONL a nivel de request, medido el {date}. El orden es secuencia causal, no tiempo transcurrido.",
    },
}


def load_cases(path: Path) -> dict[str, dict]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return {row["case"]: row for row in rows}


def fmt_number(value: int, lang: str) -> str:
    rendered = f"{value:,}"
    return rendered.replace(",", ".") if lang == "es" else rendered


def svg_text(x: float, y: float, value: str, size: float = 12, color: str | None = None, weight: int = 400, anchor: str = "start") -> str:
    color = color or COLORS["ink"]
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" '
        f'font-weight="{weight}" text-anchor="{anchor}" '
        f'font-family="ui-sans-serif, system-ui, sans-serif">{escape(value)}</text>'
    )


def multiline(parts: list[str], x: float, y: float, value: str, width_chars: int, size: float, color: str | None = None, line_height: float | None = None, weight: int = 400) -> float:
    line_height = line_height or size * 1.3
    lines = textwrap.wrap(value, width=width_chars, break_long_words=False, break_on_hyphens=False)
    for line in lines:
        parts.append(svg_text(x, y, line, size=size, color=color, weight=weight))
        y += line_height
    return y


def chip(parts: list[str], x: float, y: float, color: str, label: str, mobile: bool) -> float:
    parts.append(f'<rect x="{x:.1f}" y="{y - 9:.1f}" width="11" height="11" rx="3" fill="{color}"/>')
    parts.append(svg_text(x + 16, y, label, size=10.5 if mobile else 11, color=COLORS["muted"]))
    return x + 16 + len(label) * (5.8 if mobile else 6.2) + 18


def event_box(parts: list[str], x: float, y: float, w: float, h: float, title: str, detail: str, kind: str, mobile: bool = False) -> None:
    color = COLORS[kind]
    bg = COLORS[f"{kind}_bg"] if f"{kind}_bg" in COLORS else COLORS["panel"]
    parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="8" fill="{bg}" stroke="{color}" stroke-width="1.4"/>')
    parts.append(svg_text(x + 9, y + (17 if mobile else 18), title, size=10.8 if mobile else 11.5, weight=700))
    detail_lines = textwrap.wrap(detail, width=max(12, int(w / 5.2)), break_long_words=False)
    detail_y = y + (32 if mobile else 34)
    for line in detail_lines[:2]:
        parts.append(svg_text(x + 9, detail_y, line, size=9.8 if mobile else 10.4, color=COLORS["muted"]))
        detail_y += 11.5


def arrow(parts: list[str], x1: float, y: float, x2: float, color: str = COLORS["grid"]) -> None:
    parts.append(f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2 - 5:.1f}" y2="{y:.1f}" stroke="{color}" stroke-width="1.6"/>')
    parts.append(f'<path d="M {x2 - 5:.1f} {y - 4:.1f} L {x2:.1f} {y:.1f} L {x2 - 5:.1f} {y + 4:.1f} Z" fill="{color}"/>')


def step_title(step: dict) -> str:
    return f"{step['method']} {step['path']}"


def source_detail(step: dict, lang: str, origin_event: dict | None = None) -> tuple[str, str]:
    t = TEXT[lang]
    if step.get("revalidated") is True:
        body_bytes = origin_event.get("origin_body_bytes", 0) if origin_event else 0
        return f"{t['origin_304']} · {fmt_number(body_bytes, lang)} B", "conditional"
    if step.get("from_cache") is True:
        return t["cache_hit"], "stale" if step.get("_stale") else "cache"
    if origin_event:
        return f"{t['origin_200']} · {fmt_number(origin_event.get('origin_body_bytes', 0), lang)} B", "origin"
    return t["origin_200"], "origin"


def touches_origin(step: dict) -> bool:
    return step.get("from_cache") is not True or step.get("revalidated") is True


def event_detail_for_steps(steps: list[dict], origin_events: list[dict], index: int, lang: str) -> tuple[str, str]:
    step = steps[index]
    origin_event = None
    if touches_origin(step):
        origin_index = sum(1 for previous in steps[:index] if touches_origin(previous))
        if origin_index < len(origin_events):
            origin_event = origin_events[origin_index]
    return source_detail(step, lang, origin_event)


def render(lang: str, mobile: bool, matrix: dict, hishel_cases: dict[str, dict], httpx_cache_cases: dict[str, dict]) -> str:
    t = TEXT[lang]
    width = 360 if mobile else 900
    height = 100
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img">',
        f'<title>{escape(t["title"])}</title>',
        f'<desc>{escape(t["subtitle"])}</desc>',
        '<rect width="100%" height="100%" fill="white"/>',
    ]

    measured_at = matrix["methodology"]["measured_at"]
    fresh = hishel_cases["fresh-hit"]
    etag_case = hishel_cases["etag-revalidation"]
    nostore = hishel_cases["no-store"]
    unsafe_hishel = hishel_cases["unsafe-invalidation"]
    unsafe_httpx_cache = httpx_cache_cases["unsafe-invalidation"]

    body_bytes = etag_case["steps"][0]["body_bytes"]
    revalidation_bytes = etag_case["origin_events"][1]["origin_body_bytes"]
    etag_value = etag_case["origin_events"][1]["if_none_match"]
    body_fmt = fmt_number(body_bytes, lang)
    revalidation_fmt = fmt_number(revalidation_bytes, lang)

    if mobile:
        parts.append(svg_text(16, 25, t["title"], size=16, weight=700))
        y = multiline(parts, 16, 45, t["subtitle"], 57, 11.2, COLORS["muted"], 14)
        y += 8
    else:
        parts.append(svg_text(16, 28, t["title"], size=19, weight=700))
        parts.append(svg_text(16, 50, t["subtitle"], size=12.4, color=COLORS["muted"]))
        y = 76

    legend_y = y + (8 if mobile else 0)
    x = 16
    x = chip(parts, x, legend_y, COLORS["origin"], t["legend_origin"], mobile)
    x = chip(parts, x, legend_y, COLORS["cache"], t["legend_cache"], mobile)
    if mobile:
        x = 16
        legend_y += 18
    x = chip(parts, x, legend_y, COLORS["conditional"], t["legend_conditional"], mobile)
    chip(parts, x, legend_y, COLORS["stale"], t["legend_stale"], mobile)

    section_y = legend_y + (29 if mobile else 27)
    parts.append(svg_text(16, section_y, t["section_a"], size=12.4 if mobile else 14.5, weight=700))

    def draw_simple_row(row_y: float, label: str, case: dict, takeaway: str) -> float:
        if mobile:
            parts.append(svg_text(16, row_y, label, size=11.6, weight=700))
            box_y = row_y + 10
            positions = [16, 192]
            for index, x_pos in enumerate(positions):
                detail, kind = event_detail_for_steps(case["steps"], case["origin_events"], index, lang)
                event_box(parts, x_pos, box_y, 145, 48, step_title(case["steps"][index]), detail, kind, mobile=True)
            arrow(parts, 165, box_y + 24, 188)
            end_y = multiline(parts, 16, box_y + 67, takeaway, 53, 10.4, COLORS["muted"], 13)
            return max(row_y + 112, end_y + 10)

        parts.append(svg_text(16, row_y + 28, label, size=12, weight=700))
        box_y = row_y + 10
        positions = [185, 355]
        for index, x_pos in enumerate(positions):
            detail, kind = event_detail_for_steps(case["steps"], case["origin_events"], index, lang)
            event_box(parts, x_pos, box_y, 145, 49, step_title(case["steps"][index]), detail, kind)
        arrow(parts, 333, box_y + 25, 351)
        end_y = multiline(parts, 535, box_y + 16, takeaway, 52, 10.8, COLORS["muted"], 14)
        return max(row_y + 74, end_y + 8)

    fresh_takeaway = t["fresh_takeaway"]
    etag_takeaway = t["etag_takeaway"].format(
        etag=etag_value,
        revalidation_bytes=revalidation_fmt,
        body_bytes=body_fmt,
    )
    nostore_takeaway = t["nostore_takeaway"].format(origin_requests=len(nostore["origin_events"]))

    row_y = section_y + (14 if mobile else 12)
    row_y = draw_simple_row(row_y, t["fresh_label"], fresh, fresh_takeaway)
    row_y = draw_simple_row(row_y, t["etag_label"], etag_case, etag_takeaway)
    row_y = draw_simple_row(row_y, t["nostore_label"], nostore, nostore_takeaway)

    section_b_y = row_y + (22 if mobile else 20)
    parts.append(f'<line x1="16" y1="{section_b_y - 13:.1f}" x2="{width - 16}" y2="{section_b_y - 13:.1f}" stroke="{COLORS["grid"]}" stroke-width="1"/>')
    parts.append(svg_text(16, section_b_y, t["section_b"], size=12.4 if mobile else 14.5, weight=700))

    def mark_stale(case: dict) -> dict:
        copied = json.loads(json.dumps(case))
        final = copied["steps"][-1]
        final["_stale"] = final.get("from_cache") is True
        return copied

    def draw_unsafe_lane(row_y: float, label: str, case: dict, note: str) -> float:
        stale_note = "old" in note or "viejo" in note
        note_color = COLORS["stale"] if stale_note else COLORS["muted"]
        if mobile:
            parts.append(svg_text(16, row_y, label, size=11.6, weight=700))
            positions = [(16, row_y + 10), (181, row_y + 10), (16, row_y + 58), (181, row_y + 58)]
            for index, (x_pos, y_pos) in enumerate(positions):
                detail, kind = event_detail_for_steps(case["steps"], case["origin_events"], index, lang)
                title = f"{index + 1}. {step_title(case['steps'][index])}"
                event_box(parts, x_pos, y_pos, 150, 42, title, detail, kind, mobile=True)
            end_y = multiline(parts, 16, row_y + 114, note, 52, 10.4, note_color, 13, 700 if stale_note else 400)
            return max(row_y + 132, end_y + 10)

        parts.append(svg_text(16, row_y + 30, label, size=12, weight=700))
        positions = [176, 310, 444, 578]
        box_y = row_y + 10
        for index, x_pos in enumerate(positions):
            detail, kind = event_detail_for_steps(case["steps"], case["origin_events"], index, lang)
            event_box(parts, x_pos, box_y, 112, 49, step_title(case["steps"][index]), detail, kind)
            if index < len(positions) - 1:
                arrow(parts, x_pos + 114, box_y + 25, positions[index + 1] - 4)
        end_y = multiline(parts, 715, box_y + 16, note, 24, 10.8, note_color, 14, 700 if stale_note else 400)
        return max(row_y + 74, end_y + 8)

    hishel_marked = mark_stale(unsafe_hishel)
    httpx_marked = mark_stale(unsafe_httpx_cache)
    httpx_final_cached = unsafe_httpx_cache["steps"][-1].get("from_cache") is True
    httpx_note = t["httpx_stale_note"] if httpx_final_cached else t["httpx_fresh_note"]

    lane_y = section_b_y + (28 if mobile else 10)
    lane_y = draw_unsafe_lane(lane_y, "Hishel", hishel_marked, t["hishel_note"])
    lane_y = draw_unsafe_lane(lane_y, "httpx-cache", httpx_marked, httpx_note)

    footer = t["footer"].format(date=measured_at)
    footer_y = lane_y + (30 if mobile else 28)
    if mobile:
        footer_end = multiline(parts, 16, footer_y, footer, 57, 9.8, COLORS["muted"], 12)
    else:
        parts.append(svg_text(16, footer_y, footer, size=10.6, color=COLORS["muted"]))
        footer_end = footer_y + 12
    final_height = math.ceil(footer_end + (16 if mobile else 18))
    parts[0] = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {final_height}" width="{width}" height="{final_height}" role="img">'
    parts.append("</svg>")
    return chr(10).join(parts) + chr(10)


def render_charts(output_dir: Path) -> list[Path]:
    output_dir = Path(output_dir)
    matrix = json.loads((output_dir / "cache-matrix.json").read_text(encoding="utf-8"))
    hishel_cases = load_cases(output_dir / "hishel-cases.jsonl")
    httpx_cache_cases = load_cases(output_dir / "httpx-cache-cases.jsonl")
    chart_dir = output_dir / "charts"
    chart_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    for lang in ("en", "es"):
        for mobile in (False, True):
            suffix = "-mobile" if mobile else ""
            path = chart_dir / f"httpx-cache-request-flow-{lang}{suffix}.svg"
            path.write_text(render(lang, mobile, matrix, hishel_cases, httpx_cache_cases), encoding="utf-8")
            written.append(path)
    return written


if __name__ == "__main__":
    for chart in render_charts(OUTPUT_DIR):
        print(chart.relative_to(ROOT))
