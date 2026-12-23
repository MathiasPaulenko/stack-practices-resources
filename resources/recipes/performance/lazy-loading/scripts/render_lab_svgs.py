#!/usr/bin/env python3
"""Render the lazy-loading lab measurements as bilingual evidence SVGs."""

import html
import json
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results" / "lazy-loading-lab.json"
OUT = ROOT / "results"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
PANEL = "#f7f9fc"
BLUE = "#2563eb"
TEAL = "#0f766e"
AMBER = "#b45309"
RED = "#b42323"
FONT = "Inter, Arial, sans-serif"
MONO = "Consolas, Courier New, monospace"


def esc(value):
    return html.escape(str(value), quote=True)


def text(x, y, value, size=12, weight=400, fill=INK, anchor="start", family=FONT):
    return (
        f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def line(x1, y1, x2, y2, stroke=GRID, width=1):
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{width}"/>'


def header(width, height):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
    ]


def fmt_decimal(value, digits=1, lang="en"):
    rendered = f"{value:.{digits}f}"
    return rendered.replace(".", ",") if lang == "es" else rendered


def fmt_int(value):
    return f"{int(round(value)):,}".replace(",", " ")


def strings(lang):
    if lang == "en":
        return {
            "first_title": "What lazy loading keeps off first paint",
            "first_title_short": "First-paint savings",
            "first_subtitle": "Initial image requests and bytes for the same six-image fixture",
            "first_subtitle_short": "Same six-image fixture · initial load only",
            "requests": "requests",
            "eager": "Eager baseline",
            "native": 'Native loading="lazy"',
            "io0": "IO rootMargin 0px",
            "io600": "IO rootMargin 600px",
            "eager_sub": "everything upfront",
            "native_sub": "browser distance heuristic",
            "io0_sub": "at visibility",
            "io600_sub": "600px before visibility",
            "initial": "initial",
            "first_note": "Native lazy still fetched the near-viewport images; IO with no margin deferred everything except the eager first image.",
            "first_note_short": "IO with no margin deferred all except the eager first image.",
            "cost_title": "Lead time, CLS and LCP are separate measurements",
            "cost_title_short": "Three separate measurements",
            "cost_subtitle": "Medians from the controlled lab; units are deliberately not merged",
            "cost_subtitle_short": "Controlled-lab medians · units not merged",
            "lead_panel": "IO fetch lead before visibility",
            "cls_panel": "CLS from one delayed image",
            "lcp_panel": "LCP of an in-viewport hero",
            "root0": "rootMargin 0px",
            "root600": "rootMargin 600px",
            "unreserved": "no width/height",
            "reserved": "width/height reserved",
            "before": "ms before visible",
            "at_visibility": "effectively at visibility",
            "same_lcp_line1": "Close here. Local uncontended network can hide",
            "same_lcp_line2": "priority effects; keep heroes eager.",
            "same_lcp_short": "Close here; keep heroes eager anyway.",
            "source": "Source",
            "chrome": "Chrome",
            "viewport": "viewport",
            "measured": "measured",
        }
    return {
        "first_title": "Lo que lazy loading mantiene fuera del primer paint",
        "first_title_short": "Ahorro en primer paint",
        "first_subtitle": "Requests y bytes iniciales de imágenes para el mismo fixture de seis imágenes",
        "first_subtitle_short": "Mismo fixture de seis imágenes · solo carga inicial",
        "requests": "requests",
        "eager": "Baseline eager",
        "native": 'loading="lazy" nativo',
        "io0": "IO rootMargin 0px",
        "io600": "IO rootMargin 600px",
        "eager_sub": "todo por adelantado",
        "native_sub": "heurística de distancia del navegador",
        "io0_sub": "al hacerse visible",
        "io600_sub": "600px antes del viewport",
        "initial": "inicial",
        "first_note": "El lazy nativo igualmente trajo las imágenes cercanas al viewport; IO sin margen difirió todo menos la primera imagen eager.",
        "first_note_short": "IO sin margen difirió todo menos la primera imagen eager.",
        "cost_title": "Antelación, CLS y LCP son mediciones distintas",
        "cost_title_short": "Tres mediciones separadas",
        "cost_subtitle": "Medianas del laboratorio controlado; las unidades no se mezclan",
        "cost_subtitle_short": "Medianas de laboratorio · unidades separadas",
        "lead_panel": "Antelación del fetch de IO",
        "cls_panel": "CLS de una imagen demorada",
        "lcp_panel": "LCP de un hero dentro del viewport",
        "root0": "rootMargin 0px",
        "root600": "rootMargin 600px",
        "unreserved": "sin width/height",
        "reserved": "width/height reservados",
        "before": "ms antes de ser visible",
        "at_visibility": "prácticamente al hacerse visible",
        "same_lcp_line1": "Casi iguales. La red local puede ocultar efectos",
        "same_lcp_line2": "de prioridad; igualmente usa eager en heroes.",
        "same_lcp_short": "Casi iguales aquí; igualmente deja los heroes eager.",
        "source": "Fuente",
        "chrome": "Chrome",
        "viewport": "viewport",
        "measured": "medido",
    }


def timing_run_label(data, lang):
    count = data["methodology"]["timingLayoutRepetitions"]
    return f"mediana de {count} corridas" if lang == "es" else f"median of {count} runs"


def timing_run_summary(data, lang):
    count = data["methodology"]["timingLayoutRepetitions"]
    delay = data["methodology"]["fixtureDelayMs"]
    if lang == "es":
        return f"rootMargin/CLS/LCP: {count} corridas · demora del fixture {delay} ms"
    return f"rootMargin/CLS/LCP: {count} runs · fixture delay {delay} ms"


def source_footer(data, lang, short=False):
    s = strings(lang)
    m = data["methodology"]
    base = f"{s['source']}: results/lazy-loading-lab.json · {s['chrome']} {m['browser']} · {s['viewport']} {m['viewport']} · {s['measured']} {m['measuredAt']}"
    if short:
        return f"{s['source']}: lazy-loading-lab.json · {m['measuredAt']}"
    return base


def image_rows(data, lang):
    s = strings(lang)
    return [
        ("eager", s["eager"], s["eager_sub"], data["imageInitial"]["eager"]["median"], RED),
        ("native", s["native"], s["native_sub"], data["imageInitial"]["nativeLazy"]["median"], BLUE),
        ("io0", s["io0"], s["io0_sub"], data["imageInitial"]["observerRoot0"]["median"], TEAL),
        ("io600", s["io600"], s["io600_sub"], data["imageInitial"]["observerRoot600"]["median"], AMBER),
    ]


def request_count_label(count, lang):
    return "1 request" if count == 1 else f"{count} requests"


def render_first_desktop(data, lang):
    s = strings(lang)
    width, height = 920, 460
    parts = header(width, height)
    parts.extend([
        text(32, 42, s["first_title"], 24, 800),
        text(32, 66, s["first_subtitle"], 14, 400, MUTED),
    ])
    rows = image_rows(data, lang)
    max_bytes = max(row[3]["initialBytes"] for row in rows)
    y = 110
    bar_x, max_w = 255, 500
    for key, label, subtitle, median, color in rows:
        kib = median["initialBytes"] / 1024
        bar_w = median["initialBytes"] / max_bytes * max_w
        parts.append(text(32, y + 18, label, 13, 750))
        parts.append(text(32, y + 38, subtitle, 10.5, 500, MUTED))
        parts.append(f'<rect x="{bar_x}" y="{y}" width="{max_w}" height="30" rx="6" fill="#eef2f7"/>')
        parts.append(f'<rect x="{bar_x}" y="{y}" width="{bar_w:.2f}" height="30" rx="6" fill="{color}"/>')
        parts.append(text(bar_x + max_w + 16, y + 20, f"{request_count_label(median['initialRequests'], lang)} · {fmt_decimal(kib, 1, lang)} KiB", 12, 700, family=MONO))
        y += 68

    parts.append(line(bar_x, y - 8, bar_x + max_w, y - 8, GRID, 1))
    for tick in [0, 50, 100, 150]:
        tick_x = bar_x + (tick * 1024) / max_bytes * max_w
        parts.append(line(tick_x, y - 8, tick_x, y - 2, GRID, 1))
        parts.append(text(tick_x, y + 15, str(tick), 9.5, 400, MUTED, "middle"))
    parts.append(text(bar_x + max_w, y + 15, "KiB", 9.5, 500, MUTED, "end"))
    parts.append(text(32, 414, s["first_note"], 12, 650))
    parts.append(text(32, 438, source_footer(data, lang), 9.5, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_first_mobile(data, lang):
    s = strings(lang)
    width, height = 360, 520
    parts = header(width, height)
    parts.extend([
        text(22, 35, s["first_title_short"], 18, 800),
        text(22, 56, s["first_subtitle_short"], 10.5, 400, MUTED),
    ])
    rows = image_rows(data, lang)
    max_bytes = max(row[3]["initialBytes"] for row in rows)
    y = 88
    for key, label, subtitle, median, color in rows:
        kib = median["initialBytes"] / 1024
        bar_w = median["initialBytes"] / max_bytes * 270
        parts.append(f'<rect x="20" y="{y}" width="320" height="83" rx="10" fill="{PANEL}" stroke="{GRID}"/>')
        parts.append(text(32, y + 22, label, 12, 750))
        parts.append(text(328, y + 22, f"{median['initialRequests']} req", 10.5, 750, color, "end", MONO))
        parts.append(f'<rect x="32" y="{y + 42}" width="270" height="15" rx="4" fill="#e4eaf2"/>')
        parts.append(f'<rect x="32" y="{y + 42}" width="{bar_w:.2f}" height="15" rx="4" fill="{color}"/>')
        parts.append(text(32, y + 73, f"{fmt_decimal(kib, 1, lang)} KiB {s['initial']}", 10.5, 650, INK, family=MONO))
        y += 92
    parts.append(text(22, 466, s["first_note_short"], 10.4, 650))
    parts.append(text(22, 498, source_footer(data, lang, short=True), 9, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def small_bar(parts, x, y, width, value, maximum, color, label, value_label, lang):
    bar_w = 0 if maximum == 0 or value == 0 else max(1, abs(value) / maximum * width)
    parts.append(text(x, y, label, 11, 650, INK))
    parts.append(f'<rect x="{x}" y="{y + 10}" width="{width}" height="12" rx="3" fill="#e4eaf2"/>')
    parts.append(f'<rect x="{x}" y="{y + 10}" width="{bar_w:.2f}" height="12" rx="3" fill="{color}"/>')
    parts.append(text(x + width, y, value_label, 10.5, 750, INK, "end", MONO))


def render_cost_desktop(data, lang):
    s = strings(lang)
    width, height = 920, 500
    parts = header(width, height)
    parts.extend([
        text(32, 42, s["cost_title"], 24, 800),
        text(32, 66, s["cost_subtitle"], 14, 400, MUTED),
    ])

    panels = [(32, s["lead_panel"]), (329, s["cls_panel"]), (626, s["lcp_panel"])]
    for x, title in panels:
        parts.append(f'<rect x="{x}" y="92" width="262" height="292" rx="12" fill="{PANEL}" stroke="{GRID}"/>')
        parts.append(text(x + 18, 122, title, 13, 800))

    lead0 = data["intersectionObserverLead"]["root0"]["median"]["leadMs"]
    lead600 = data["intersectionObserverLead"]["root600"]["median"]["leadMs"]
    x = 50
    small_bar(parts, x, 164, 190, abs(lead0), 200, TEAL, s["root0"], f"{fmt_decimal(lead0, 1, lang)} ms", lang)
    small_bar(parts, x, 220, 190, lead600, 200, BLUE, s["root600"], f"+{fmt_decimal(lead600, 1, lang)} ms", lang)
    parts.append(text(x, 285, s["at_visibility"], 10.5, 500, MUTED))
    parts.append(text(x, 304, f"+{fmt_decimal(lead600, 0, lang)} {s['before']}", 10.5, 650, INK))

    cls_unreserved = data["cls"]["unreserved"]["median"]["cls"]
    cls_reserved = data["cls"]["reserved"]["median"]["cls"]
    x = 347
    small_bar(parts, x, 164, 190, cls_unreserved, 0.025, RED, s["unreserved"], fmt_decimal(cls_unreserved, 3, lang), lang)
    small_bar(parts, x, 220, 190, cls_reserved, 0.025, TEAL, s["reserved"], fmt_decimal(cls_reserved, 3, lang), lang)
    parts.append(text(x, 285, "CLS", 10.5, 500, MUTED, family=MONO))
    parts.append(text(x, 304, timing_run_label(data, lang), 10.5, 500, MUTED))

    eager_lcp = data["lcpHero"]["eager"]["median"]["lcpMs"]
    lazy_lcp = data["lcpHero"]["lazy"]["median"]["lcpMs"]
    x = 644
    small_bar(parts, x, 164, 190, eager_lcp, 400, BLUE, "loading=eager", f"{fmt_decimal(eager_lcp, 0, lang)} ms", lang)
    small_bar(parts, x, 220, 190, lazy_lcp, 400, AMBER, "loading=lazy", f"{fmt_decimal(lazy_lcp, 0, lang)} ms", lang)
    parts.append(text(x, 278, s["same_lcp_line1"], 9.7, 650))
    parts.append(text(x, 296, s["same_lcp_line2"], 9.7, 650))

    parts.append(text(32, 425, timing_run_summary(data, lang), 10.5, 500, MUTED, family=MONO))
    parts.append(text(32, 456, source_footer(data, lang), 9.5, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_cost_mobile(data, lang):
    s = strings(lang)
    width, height = 360, 620
    parts = header(width, height)
    parts.extend([
        text(22, 35, s["cost_title_short"], 18, 800),
        text(22, 56, s["cost_subtitle_short"], 10.5, 400, MUTED),
    ])

    lead0 = data["intersectionObserverLead"]["root0"]["median"]["leadMs"]
    lead600 = data["intersectionObserverLead"]["root600"]["median"]["leadMs"]
    cls_unreserved = data["cls"]["unreserved"]["median"]["cls"]
    cls_reserved = data["cls"]["reserved"]["median"]["cls"]
    eager_lcp = data["lcpHero"]["eager"]["median"]["lcpMs"]
    lazy_lcp = data["lcpHero"]["lazy"]["median"]["lcpMs"]

    panels = [
        (82, s["lead_panel"], [
            (s["root0"], abs(lead0), 200, TEAL, f"{fmt_decimal(lead0, 1, lang)} ms"),
            (s["root600"], lead600, 200, BLUE, f"+{fmt_decimal(lead600, 1, lang)} ms"),
        ]),
        (238, s["cls_panel"], [
            (s["unreserved"], cls_unreserved, 0.025, RED, fmt_decimal(cls_unreserved, 3, lang)),
            (s["reserved"], cls_reserved, 0.025, TEAL, fmt_decimal(cls_reserved, 3, lang)),
        ]),
        (394, s["lcp_panel"], [
            ("loading=eager", eager_lcp, 400, BLUE, f"{fmt_decimal(eager_lcp, 0, lang)} ms"),
            ("loading=lazy", lazy_lcp, 400, AMBER, f"{fmt_decimal(lazy_lcp, 0, lang)} ms"),
        ]),
    ]

    for y, title, rows in panels:
        parts.append(f'<rect x="20" y="{y}" width="320" height="136" rx="10" fill="{PANEL}" stroke="{GRID}"/>')
        parts.append(text(32, y + 24, title, 12, 800))
        row_y = y + 47
        for label, value, maximum, color, value_label in rows:
            small_bar(parts, 32, row_y, 238, value, maximum, color, label, value_label, lang)
            row_y += 48

    parts.append(text(22, 560, s["same_lcp_short"], 10.3, 650))
    parts.append(text(22, 594, source_footer(data, lang, short=True), 9, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def validate(path):
    ElementTree.parse(path)
    source = path.read_text(encoding="utf-8")
    for token in ["&nbsp;", "&rarr;", "&middot;", "<script"]:
        if token in source:
            raise ValueError(f"{path.name} contains forbidden token {token}")


def main():
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    outputs = []
    for lang, suffix in [("en", ""), ("es", ".es")]:
        outputs.extend([
            (OUT / f"lazy-loading-first-load-requests{suffix}.svg", render_first_desktop(data, lang)),
            (OUT / f"lazy-loading-first-load-requests-mobile{suffix}.svg", render_first_mobile(data, lang)),
            (OUT / f"lazy-loading-measurement-matrix{suffix}.svg", render_cost_desktop(data, lang)),
            (OUT / f"lazy-loading-measurement-matrix-mobile{suffix}.svg", render_cost_mobile(data, lang)),
        ])
    for path, content in outputs:
        path.write_text(content, encoding="utf-8", newline="\n")
        validate(path)
    print(f"rendered {len(outputs)} lab SVGs")


if __name__ == "__main__":
    main()
