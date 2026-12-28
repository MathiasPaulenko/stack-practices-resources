#!/usr/bin/env python3
"""Build the localized SVG evidence charts from lab outputs.

Sources (regenerate first if stale):
  data/query_scaling.json     <- queries_dataset.py
  data/staleness_trace.json   <- staleness_trace.py

Writes charts/*.svg in EN/ES x desktop/mobile, then the site copies them
to public/assets/images/.
"""

from __future__ import annotations

import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "charts"

COLORS = {
    "bar": "#2563eb",
    "warn": "#dc2626",
    "warn_light": "#fee2e2",
    "ok": "#059669",
    "text": "#334155",
    "heading": "#0f172a",
    "muted": "#64748b",
    "grid": "#e2e8f0",
    "panel": "#f8fafc",
}

LABELS = {
    "en": {
        "q_title": "Every repeated find is a round-trip — unless the map answers",
        "q_mobile_title": "Repeated finds, counted",
        "q_subtitle": "find_by_id(1) N times on a 2-row sqlite table · SELECTs counted by CountingConnection",
        "q_mobile_subtitle": "find_by_id(1) N times · SELECTs counted",
        "q_with": "with IdentityMap",
        "q_without": "without the map",
        "q_x": "find_by_id calls",
        "q_y": "SELECTs issued",
        "q_flat_note": "the map answers after the first load",
        "q_caveat": "The count is deterministic: the map serves the instance in memory, so only the first find reaches sqlite. Speed is a side effect — the same-instance guarantee is the point.",
        "q_mobile_caveat": "Deterministic: the map serves the instance in memory; only the first find reaches sqlite.",
        "q_source": "Source: data/query_scaling.json (queries_dataset.py)",
        "s_title": "A map that outlives its unit of work serves the old row",
        "s_mobile_title": "The stale read, event by event",
        "s_subtitle": "staleness_trace.py · real sqlite file, two writer connections · values observed by the run",
        "s_mobile_subtitle": "staleness_trace.py · two real connections",
        "s_lane_a": "conn A — long-lived map",
        "s_lane_a_mobile": "conn A + map",
        "s_lane_b": "conn B — other writer",
        "s_lane_b_mobile": "conn B",
        "s_lane_db": "database",
        "s_lane_db_mobile": "db",
        "s_hit": "map hit — never reaches the db",
        "s_caveat": "Step 3 is the stale read: conn A's map answers 'Alice' while the committed row says 'Alice Updated'. Only a fresh map — a new unit of work — sees the new state.",
        "s_mobile_caveat": "Step 3 is the stale read: the map serves 'Alice' while the row says 'Alice Updated'. A fresh map sees the new state.",
        "s_source": "Source: data/staleness_trace.json (staleness_trace.py)",
    },
    "es": {
        "q_title": "Cada find repetido es un round-trip — salvo que responda el mapa",
        "q_mobile_title": "Finds repetidos, contados",
        "q_subtitle": "find_by_id(1) N veces sobre una tabla sqlite de 2 filas · SELECTs contadas por CountingConnection",
        "q_mobile_subtitle": "find_by_id(1) N veces · SELECTs contadas",
        "q_with": "con IdentityMap",
        "q_without": "sin el mapa",
        "q_x": "llamadas a find_by_id",
        "q_y": "SELECTs emitidas",
        "q_flat_note": "el mapa responde tras la primera carga",
        "q_caveat": "El conteo es determinista: el mapa sirve la instancia en memoria, así que solo el primer find llega a sqlite. La velocidad es un efecto secundario — la garantía misma-instancia es lo importante.",
        "q_mobile_caveat": "Determinista: el mapa sirve la instancia en memoria; solo el primer find llega a sqlite.",
        "q_source": "Fuente: data/query_scaling.json (queries_dataset.py)",
        "s_title": "Un mapa que sobrevive a su unidad de trabajo sirve la fila vieja",
        "s_mobile_title": "La lectura obsoleta, evento a evento",
        "s_subtitle": "staleness_trace.py · archivo sqlite real, dos conexiones escritoras · valores observados por la corrida",
        "s_mobile_subtitle": "staleness_trace.py · dos conexiones reales",
        "s_lane_a": "conn A — mapa longevo",
        "s_lane_a_mobile": "conn A + mapa",
        "s_lane_b": "conn B — otro escritor",
        "s_lane_b_mobile": "conn B",
        "s_lane_db": "base de datos",
        "s_lane_db_mobile": "bd",
        "s_hit": "acierto del mapa — nunca llega a la bd",
        "s_caveat": "El paso 3 es la lectura obsoleta: el mapa de conn A responde 'Alice' mientras la fila confirmada dice 'Alice Updated'. Solo un mapa fresco — una unidad de trabajo nueva — ve el estado nuevo.",
        "s_mobile_caveat": "El paso 3 es la lectura obsoleta: el mapa sirve 'Alice' mientras la fila dice 'Alice Updated'. Un mapa fresco ve el estado nuevo.",
        "s_source": "Fuente: data/staleness_trace.json (staleness_trace.py)",
    },
}


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def text(x: float, y: float, content: str, size: int, color: str,
         weight: int = 400, anchor: str = "start", family: str | None = None) -> str:
    fam = family or "Inter, ui-sans-serif, system-ui, sans-serif"
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{fam}" '
        f'font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{esc(content)}</text>'
    )


def mono(x: float, y: float, content: str, size: int, color: str,
         weight: int = 400, anchor: str = "start") -> str:
    return text(x, y, content, size, color, weight, anchor,
                family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace")


def wrap_note(note: str, width: int) -> list[str]:
    words = note.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) > width and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def svg_open(width: int, height: int, title: str, desc: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(title)}</title>',
        f'<desc id="desc">{esc(desc)}</desc>',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(28, 44, title, 20 if width < 600 else 27, COLORS["heading"], 700),
    ]


def render_queries(points: list[dict], lang: str, mobile: bool) -> str:
    labels = LABELS[lang]
    width = 430 if mobile else 980
    height = 460 if mobile else 480
    left = 56 if mobile else 72
    right = 24 if mobile else 40
    top = 120 if mobile else 118
    bottom = 168 if mobile else 150
    plot_w = width - left - right
    plot_h = height - top - bottom
    n_max = max(p["find_calls"] for p in points)
    y_max = n_max

    title = labels["q_mobile_title" if mobile else "q_title"]
    subtitle = labels["q_mobile_subtitle" if mobile else "q_subtitle"]
    caveat = labels["q_mobile_caveat" if mobile else "q_caveat"]

    def px(n: float) -> float:
        return left + plot_w * n / n_max

    def py(v: float) -> float:
        return top + plot_h * (1 - v / y_max)

    parts = svg_open(width, height, title, f"{subtitle}. {caveat}")
    parts.append(text(28, 70, subtitle, 11 if mobile else 14, COLORS["muted"]))

    # gridlines + y ticks
    for tick in (0, 25, 50, 75, 100):
        y = py(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width - right}" y2="{y:.1f}" stroke="{COLORS["grid"]}" stroke-width="1"/>')
        parts.append(text(left - 10, y + 4, str(tick), 11, COLORS["muted"], anchor="end"))
    if not mobile:
        parts.append(text(width - right, top - 10, labels["q_y"], 10, COLORS["muted"], anchor="end"))

    # x ticks at measured call counts — on mobile only the spread-out values
    tick_ns = {1, 10, 50, 100} if mobile else {p["find_calls"] for p in points}
    for p in points:
        if p["find_calls"] not in tick_ns:
            continue
        x = px(p["find_calls"])
        parts.append(text(x, top + plot_h + 22, str(p["find_calls"]), 10 if mobile else 11, COLORS["muted"], anchor="middle"))
    parts.append(text(left + plot_w / 2, top + plot_h + 44, labels["q_x"], 10 if mobile else 11, COLORS["muted"], anchor="middle"))

    def polyline(key: str, color: str, width_px: float) -> str:
        pts = " ".join(f"{px(p['find_calls']):.1f},{py(p[key]):.1f}" for p in points)
        dots = "".join(
            f'<circle cx="{px(p["find_calls"]):.1f}" cy="{py(p[key]):.1f}" r="4" fill="{color}"/>'
            for p in points
        )
        return f'<polyline points="{pts}" fill="none" stroke="{color}" stroke-width="{width_px}"/>' + dots

    parts.append(polyline("selects_without_map", COLORS["warn"], 2.5))
    parts.append(polyline("selects_with_map", COLORS["bar"], 2.5))

    # annotations at the extremes
    last = points[-1]
    parts.append(text(px(last["find_calls"]) - 10, py(last["selects_without_map"]) + 4, "100", 12, COLORS["warn"], 700, anchor="end"))
    parts.append(text(px(last["find_calls"]) - 4, py(last["selects_with_map"]) - 10, "1", 12, COLORS["bar"], 700, anchor="end"))

    # legend
    legend_y = top - 20
    lx = left
    for color, key in ((COLORS["warn"], "q_without"), (COLORS["bar"], "q_with")):
        parts.append(f'<rect x="{lx}" y="{legend_y - 11}" width="14" height="14" rx="4" fill="{color}"/>')
        label = labels[key]
        parts.append(text(lx + 20, legend_y, label, 11 if mobile else 12, COLORS["text"], 600))
        lx += 20 + len(label) * (6.4 if mobile else 7.4) + 26

    # flat-line note
    note_x = px(30)
    parts.append(text(note_x, py(6), labels["q_flat_note"], 11 if mobile else 12, COLORS["bar"], 600))

    note_y = top + plot_h + 74
    for offset, line in enumerate(wrap_note(caveat, 46 if mobile else 100)):
        parts.append(text(28, note_y + offset * 18, line, 11 if mobile else 12, COLORS["muted"]))
    parts.append(text(28, note_y + len(wrap_note(caveat, 46 if mobile else 100)) * 18 + 10, labels["q_source"], 10, COLORS["muted"]))
    parts.append("</svg>")
    return "\n".join(parts)


LANE_TAGS = {"conn_a": "conn A", "conn_b": "conn B", "db": "db"}


def render_staleness_mobile(events: list[dict], labels: dict) -> str:
    """Vertical event list — the horizontal swimlane can't fit 430px."""
    width, height = 430, 540
    title = labels["s_mobile_title"]
    subtitle = labels["s_mobile_subtitle"]
    caveat = labels["s_mobile_caveat"]

    parts = svg_open(width, height, title, f"{subtitle}. {caveat}")
    parts.append(text(28, 68, subtitle, 11, COLORS["muted"]))

    y = 118
    for e in events:
        stale = e["step"] == 3
        edge = COLORS["warn"] if stale else COLORS["bar"]
        parts.append(f'<rect x="20" y="{y - 16}" width="{width - 40}" height="58" rx="8" fill="{"#fef2f2" if stale else COLORS["panel"]}"/>')
        parts.append(f'<circle cx="40" cy="{y + 10}" r="11" fill="{edge}"/>')
        parts.append(text(40, y + 14, str(e["step"]), 11, "#ffffff", 700, anchor="middle"))
        parts.append(mono(60, y + 2, e["action"], 11, COLORS["text"], 650))
        parts.append(text(width - 30, y + 2, LANE_TAGS[e["actor"]], 10, COLORS["muted"], 650, anchor="end"))
        result = labels["s_hit"] if stale else e["result"]
        parts.append(text(60, y + 18, result, 9, COLORS["warn"] if stale else COLORS["muted"]))
        parts.append(mono(60, y + 34, e["value"], 11, COLORS["warn"] if stale else COLORS["ok"], 650))
        y += 62

    note_y = y + 18
    for offset, line in enumerate(wrap_note(caveat, 52)):
        parts.append(text(28, note_y + offset * 16, line, 11, COLORS["muted"]))
    parts.append(text(28, note_y + len(wrap_note(caveat, 52)) * 16 + 12, labels["s_source"], 9, COLORS["muted"]))
    parts.append("</svg>")
    return "\n".join(parts)


def render_staleness(events: list[dict], lang: str, mobile: bool) -> str:
    labels = LABELS[lang]
    if mobile:
        return render_staleness_mobile(events, labels)
    width, height = 980, 470
    lane_label_w = 168
    top = 110
    lane_h = 78
    lanes = [
        ("conn_a", labels["s_lane_a"]),
        ("conn_b", labels["s_lane_b"]),
        ("db", labels["s_lane_db"]),
    ]
    lane_y = {actor: top + i * lane_h for i, (actor, _) in enumerate(lanes)}

    title = labels["s_title"]
    subtitle = labels["s_subtitle"]
    caveat = labels["s_caveat"]
    hit_label = labels["s_hit"]

    def ex(step: int) -> float:
        return 268 + (900 - 268) * (step - 1) / (len(events) - 1)

    parts = svg_open(width, height, title, f"{subtitle}. {caveat}")
    parts.append(text(28, 68, subtitle, 13, COLORS["muted"]))

    # lane bands and labels
    for i, (actor, name) in enumerate(lanes):
        y = lane_y[actor]
        if i % 2 == 0:
            parts.append(f'<rect x="14" y="{y}" width="{width - 28}" height="{lane_h}" rx="8" fill="{COLORS["panel"]}"/>')
        parts.append(text(24, y + lane_h / 2 + 4, name, 12, COLORS["muted"], 650))

    # event cards
    for e in events:
        cx = ex(e["step"])
        cy = lane_y[e["actor"]] + lane_h / 2
        stale = e["step"] == 3
        edge = COLORS["warn"] if stale else COLORS["bar"]
        parts.append(f'<circle cx="{cx}" cy="{cy - 22}" r="11" fill="{edge}"/>')
        parts.append(text(cx, cy - 18, str(e["step"]), 11, "#ffffff", 700, anchor="middle"))
        parts.append(mono(cx, cy + 2, e["action"], 11, COLORS["text"], 650, anchor="middle"))
        if e["result"]:
            label = hit_label if stale else e["result"]
            parts.append(text(cx, cy + 20, label, 10,
                              COLORS["warn"] if stale else COLORS["muted"], 400, anchor="middle"))
        if e["value"]:
            parts.append(mono(cx, cy + 38, e["value"], 11,
                              COLORS["warn"] if stale else COLORS["ok"], 650, anchor="middle"))

    # arrows: db interactions only — step1 A→db read, step2 B→db write, step6 A→db read
    def arrow(x1: float, y1: float, x2: float, y2: float, color: str, dash: str | None = None) -> str:
        d = f' stroke-dasharray="{dash}"' if dash else ""
        return (
            f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="1.5"{d}/>'
            f'<circle cx="{x2:.1f}" cy="{y2:.1f}" r="3.5" fill="{color}"/>'
        )

    a_y = lane_y["conn_a"] + lane_h / 2
    b_y = lane_y["conn_b"] + lane_h / 2
    d_y = lane_y["db"] + lane_h / 2
    parts.append(arrow(ex(1), a_y + 44, ex(1), d_y - 8, COLORS["muted"]))          # A reads db
    parts.append(arrow(ex(2), b_y + 44, ex(2), d_y - 8, COLORS["warn"], "4 3"))   # B writes db
    parts.append(arrow(ex(6), a_y + 44, ex(6), d_y - 8, COLORS["muted"]))          # fresh A reads db
    # the non-arrow: step 3 stays inside lane A — a small self-loop
    parts.append(
        f'<path d="M {ex(3) - 16} {a_y + 40} Q {ex(3)} {a_y + 56} {ex(3) + 16} {a_y + 40}" '
        f'fill="none" stroke="{COLORS["warn"]}" stroke-width="1.5" stroke-dasharray="4 3"/>'
    )

    note_y = top + 3 * lane_h + 34
    for offset, line in enumerate(wrap_note(caveat, 104)):
        parts.append(text(28, note_y + offset * 18, line, 12, COLORS["muted"]))
    parts.append(text(28, note_y + len(wrap_note(caveat, 104)) * 18 + 10, labels["s_source"], 10, COLORS["muted"]))
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    OUT_DIR.mkdir(exist_ok=True)
    scaling = json.loads((HERE / "data" / "query_scaling.json").read_text(encoding="utf-8"))
    trace = json.loads((HERE / "data" / "staleness_trace.json").read_text(encoding="utf-8"))

    for lang in ("en", "es"):
        suffix = "" if lang == "en" else ".es"
        for mobile in (False, True):
            tag = "-mobile" if mobile else ""
            (OUT_DIR / f"identity-map-queries{tag}{suffix}.svg").write_text(
                render_queries(scaling["points"], lang, mobile), encoding="utf-8"
            )
            (OUT_DIR / f"identity-map-staleness{tag}{suffix}.svg").write_text(
                render_staleness(trace["events"], lang, mobile), encoding="utf-8"
            )
            print(f"charts/identity-map-*{tag}{suffix}.svg")


if __name__ == "__main__":
    main()
