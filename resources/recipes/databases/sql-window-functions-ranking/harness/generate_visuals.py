#!/usr/bin/env python3
"""Generate SVG visuals for the window-functions lab from fixture data and measured scaling results."""

from __future__ import annotations

import json
import math
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

COLORS = {
    "ink": "#172033",
    "muted": "#5d6b82",
    "grid": "#d8e0ea",
    "amber": "#d97706",
    "blue": "#2563eb",
    "blue_fill": "#dbe7fb",
    "amber_fill": "#fde8c8",
    "panel": "#f6f8fb",
    "hole": "#b91c1c",
    "green": "#047857",
}

FONT = "Inter, Arial, sans-serif"

# Fixture: revenue_entries from sql/*/00_setup.sql (same rows the harness inserts).
ENTRIES = [
    {"id": 1, "date": "2026-01-01", "amount": 100},
    {"id": 2, "date": "2026-01-01", "amount": 200},
    {"id": 3, "date": "2026-01-02", "amount": 150},
    {"id": 4, "date": "2026-01-03", "amount": 50},
    {"id": 5, "date": "2026-01-04", "amount": 75},
]

# Frame contents per output row, derived from the fixture semantics verified by query 04.
RANGE_SPANS = {1: (1, 2), 2: (1, 2), 3: (1, 3), 4: (1, 4), 5: (1, 5)}
ROWS_SPANS = {1: (1, 1), 2: (1, 2), 3: (1, 3), 4: (1, 4), 5: (1, 5)}
RANGE_SUMS = {1: 300, 2: 300, 3: 450, 4: 500, 5: 575}
ROWS_SUMS = {1: 100, 2: 300, 3: 450, 4: 500, 5: 575}

MONTH_ABBR = {
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "es": ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"],
}


def fmt_num(value: float, lang: str) -> str:
    if value < 0.1:
        formatted = f"{value:.3f}".rstrip("0").rstrip(".")
    elif value < 1:
        formatted = f"{value:.2f}".rstrip("0").rstrip(".")
    elif value < 10:
        formatted = f"{value:.2f}".rstrip("0").rstrip(".")
    else:
        formatted = f"{value:.1f}".rstrip("0").rstrip(".")
    return formatted.replace(".", ",") if lang == "es" else formatted


def text(x, y, size, content, fill=COLORS["ink"], weight=400, anchor="start", extra=""):
    return (
        f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
        f'fill="{fill}" text-anchor="{anchor}"{extra}>{escape(str(content))}</text>'
    )


def svg_open(width, height):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
    ]


# ---------------------------------------------------------------------------
# Diagram 1: what each row's frame actually covers (RANGE peers vs ROWS)
# ---------------------------------------------------------------------------

def frame_panel(parts, x0, y0, panel_w, spans, sums, lang, compact=False):
    col_w = 50 if not compact else 52
    label_w = 46 if not compact else 42
    cx = x0 + label_w
    lane_h = 40 if not compact else 38
    top = y0 + 62

    # Fixture ruler
    for index, entry in enumerate(ENTRIES):
        x = cx + index * col_w
        parts.append(text(x + col_w / 2, top - 34, 10, f"#{entry['id']}", weight=700, anchor="middle"))
        date_label = f"Jan {int(entry['date'][-2:])}" if lang == "en" else f"{int(entry['date'][-2:])} ene"
        parts.append(text(x + col_w / 2, top - 21, 9, date_label, fill=COLORS["muted"], anchor="middle"))
        parts.append(text(x + col_w / 2, top - 8, 9, entry["amount"], fill=COLORS["muted"], anchor="middle"))
        parts.append(
            f'<line x1="{x}" y1="{top - 4}" x2="{x}" y2="{top + lane_h * 5}" '
            f'stroke="{COLORS["grid"]}" stroke-width="1" stroke-dasharray="2,3"/>'
        )

    row_label = "row" if lang == "en" else "fila"
    for row in range(1, 6):
        y = top + (row - 1) * lane_h
        parts.append(text(x0 + 2, y + 16, 10, f"{row_label} {row}", fill=COLORS["muted"]))
        start, end = spans[row]
        x_start = cx + (start - 1) * col_w + 2
        x_end = cx + end * col_w - 2
        # Normal part: columns up to the current row.
        normal_end = min(end, row)
        x_normal_end = cx + normal_end * col_w - 2
        parts.append(
            f'<rect x="{x_start}" y="{y + 3}" width="{x_normal_end - x_start}" height="18" rx="4" '
            f'fill="{COLORS["blue_fill"]}" stroke="{COLORS["blue"]}" stroke-width="1.5"/>'
        )
        if end > row:
            # Forward reach: rows after the current one entering through the peer group.
            x_fwd_start = cx + row * col_w + 2 if row >= start else x_start
            x_fwd_start = max(x_fwd_start, cx + (row) * col_w + 2)
            parts.append(
                f'<rect x="{x_fwd_start}" y="{y + 3}" width="{x_end - x_fwd_start}" height="18" rx="4" '
                f'fill="{COLORS["amber_fill"]}" stroke="{COLORS["amber"]}" stroke-width="1.5"/>'
            )
        parts.append(
            text(x_end + 7, y + 16, 11, f"= {sums[row]}", weight=700)
        )


def frame_diagram(lang: str, mobile: bool) -> tuple[str, int, int]:
    if lang == "es":
        title = "Qué filas cubre realmente cada frame"
        subtitle = "fixture revenue_entries · RANGE por defecto vs ROWS explícito · verificado en queries/04"
        range_label = "RANGE por defecto (sin frame explícito)"
        rows_label = "ROWS explícito con desempate único"
        note1 = "La fila 1 ya suma la fila 2: misma fecha de venta,"
        note2 = "mismo grupo de peers — el frame llega hasta el final del grupo."
        source = "Fuente: sql/postgres/00_setup.sql + expected/04_running_total_frames.json"
    else:
        title = "What each row's frame actually covers"
        subtitle = "revenue_entries fixture · default RANGE vs explicit ROWS · verified in queries/04"
        range_label = "Default RANGE (no frame written)"
        rows_label = "Explicit ROWS with a unique tiebreaker"
        note1 = "Row 1 already sums row 2: same sale_date means"
        note2 = "same peer group — the frame ends at the group's last peer."
        source = "Source: sql/postgres/00_setup.sql + expected/04_running_total_frames.json"

    if mobile:
        width, height = 430, 740
        parts = svg_open(width, height)
        parts.append(text(24, 40, 18, title, weight=800))
        parts.append(text(24, 60, 10.5, subtitle, fill=COLORS["muted"]))
        parts.append(text(24, 96, 12, range_label, weight=700, fill=COLORS["amber"]))
        frame_panel(parts, 24, 108, 380, RANGE_SPANS, RANGE_SUMS, lang, compact=True)
        parts.append(f'<rect x="24" y="368" width="12" height="12" rx="2" fill="{COLORS["amber_fill"]}" stroke="{COLORS["amber"]}"/>')
        parts.append(text(42, 378, 9.5, note1, fill=COLORS["muted"]))
        parts.append(text(42, 391, 9.5, note2, fill=COLORS["muted"]))
        parts.append(text(24, 430, 12, rows_label, weight=700, fill=COLORS["blue"]))
        frame_panel(parts, 24, 442, 380, ROWS_SPANS, ROWS_SUMS, lang, compact=True)
        parts.append(text(24, height - 14, 9, source, fill=COLORS["muted"]))
    else:
        width, height = 760, 500
        parts = svg_open(width, height)
        parts.append(text(32, 40, 21, title, weight=800))
        parts.append(text(32, 62, 12, subtitle, fill=COLORS["muted"]))
        parts.append(text(32, 100, 13, range_label, weight=700, fill=COLORS["amber"]))
        parts.append(text(396, 100, 13, rows_label, weight=700, fill=COLORS["blue"]))
        frame_panel(parts, 32, 112, 330, RANGE_SPANS, RANGE_SUMS, lang)
        frame_panel(parts, 396, 112, 330, ROWS_SPANS, ROWS_SUMS, lang)
        note_y = 112 + 62 + 5 * 40 + 22
        parts.append(f'<rect x="32" y="{note_y - 10}" width="12" height="12" rx="2" fill="{COLORS["amber_fill"]}" stroke="{COLORS["amber"]}"/>')
        parts.append(text(50, note_y + 1, 10, note1, fill=COLORS["muted"]))
        parts.append(text(50, note_y + 15, 10, note2, fill=COLORS["muted"]))
        parts.append(text(32, height - 14, 9.5, source, fill=COLORS["muted"]))
    return "\n".join(parts) + "\n</svg>\n", width, height


# ---------------------------------------------------------------------------
# Diagram 2: LAG counts row positions, not calendar months
# ---------------------------------------------------------------------------

def slot_index(year, month):
    idx = 0
    for y, start, end in ((2025, 1, 12), (2026, 1, 7)):
        for m in range(start, end + 1):
            if (y, m) == (year, month):
                return idx
            idx += 1
    raise ValueError((year, month))


def lag_diagram(lang: str, mobile: bool) -> tuple[str, int, int]:
    abbr = MONTH_ABBR[lang]
    if lang == "es":
        title = "LAG cuenta filas, no meses de calendario" if mobile else "LAG cuenta posiciones de fila, no meses de calendario"
        subtitle = "fixture monthly_revenue · jun 2025 ausente a propósito · verificado en queries/06 y 07"
        missing = "ausente"
        lag_note1 = "LAG(revenue, 12) retrocede 12 posiciones de fila"
        lag_note2 = "desde jun 2026 → aterriza en may 2025 · 1100"
        cal_note1 = "la pregunta de calendario apunta a jun 2025,"
        cal_note2 = "que no existe → NULL es la respuesta honesta"
        pos_label = "posición de fila según LAG"
        source = "Fuente: sql/postgres/00_setup.sql + expected/06_lag_twelve_rows_back.json"
    else:
        title = "LAG counts row positions, not calendar months"
        subtitle = "monthly_revenue fixture · June 2025 deliberately missing · verified in queries/06 and 07"
        missing = "missing"
        lag_note1 = "LAG(revenue, 12) steps 12 row positions back"
        lag_note2 = "from Jun 2026 → lands on May 2025 · 1100"
        cal_note1 = "the calendar question points at June 2025,"
        cal_note2 = "which doesn't exist → NULL is the honest answer"
        pos_label = "row position as LAG sees it"
        source = "Source: sql/postgres/00_setup.sql + expected/06_lag_twelve_rows_back.json"

    # Calendar slots 2025-01 .. 2026-07 inclusive (19 slots, index 5 is the hole).
    slots = []
    idx = 0
    position = 0
    for y, start, end in ((2025, 1, 12), (2026, 1, 7)):
        for m in range(start, end + 1):
            is_hole = (y, m) == (2025, 6)
            if not is_hole:
                position += 1
            months_since_start = (y - 2025) * 12 + (m - 1)
            revenue = None if is_hole else 1000 + 25 * months_since_start
            slots.append({"year": y, "month": m, "hole": is_hole, "pos": position if not is_hole else None, "revenue": revenue})
            idx += 1

    jun2026 = next(s for s in slots if (s["year"], s["month"]) == (2026, 6))
    may2025 = next(s for s in slots if (s["year"], s["month"]) == (2025, 5))
    hole = next(s for s in slots if s["hole"])

    if mobile:
        width, height = 430, 770
        parts = svg_open(width, height)
        parts.append(text(22, 38, 17, title, weight=800))
        parts.append(text(22, 57, 10, subtitle, fill=COLORS["muted"]))
        parts.append(text(350, 96, 9.5, pos_label, fill=COLORS["muted"], anchor="end"))
        top = 106
        row_h = 28
        ann_x = 300

        def slot_y(s):
            return top + slots.index(s) * row_h

        for s in slots:
            y = slot_y(s)
            label = f"{abbr[s['month'] - 1]} {str(s['year'])[2:]}"
            parts.append(text(24, y + 15, 10.5, label, weight=600))
            if s["hole"]:
                parts.append(
                    f'<rect x="86" y="{y + 2}" width="96" height="20" rx="4" fill="none" '
                    f'stroke="{COLORS["hole"]}" stroke-width="1.5" stroke-dasharray="4,3"/>'
                )
                parts.append(text(134, y + 16, 9.5, missing, fill=COLORS["hole"], anchor="middle", weight=600))
            else:
                parts.append(
                    f'<rect x="86" y="{y + 2}" width="96" height="20" rx="4" '
                    f'fill="{COLORS["panel"]}" stroke="{COLORS["grid"]}" stroke-width="1"/>'
                )
                parts.append(text(134, y + 16, 10, s["revenue"], anchor="middle"))
                parts.append(text(400, y + 16, 9, s["pos"], fill=COLORS["muted"], anchor="end"))

        # Highlight the three key rows with colored left markers + inline notes.
        for s, color in ((jun2026, COLORS["ink"]), (may2025, COLORS["amber"]), (hole, COLORS["blue"])):
            y = slot_y(s)
            parts.append(f'<rect x="16" y="{y + 2}" width="4" height="20" rx="2" fill="{color}"/>')

        note_y = top + len(slots) * row_h + 30
        parts.append(f'<rect x="22" y="{note_y - 12}" width="10" height="10" rx="2" fill="{COLORS["amber"]}"/>')
        parts.append(text(38, note_y - 3, 9.5, lag_note1, fill=COLORS["ink"]))
        parts.append(text(38, note_y + 10, 9.5, lag_note2, fill=COLORS["ink"]))
        parts.append(f'<rect x="22" y="{note_y + 24}" width="10" height="10" rx="2" fill="{COLORS["blue"]}"/>')
        parts.append(text(38, note_y + 33, 9.5, cal_note1, fill=COLORS["ink"]))
        parts.append(text(38, note_y + 46, 9.5, cal_note2, fill=COLORS["ink"]))
        parts.append(text(22, height - 12, 8.5, source, fill=COLORS["muted"]))
    else:
        width, height = 760, 406
        parts = svg_open(width, height)
        parts.append(text(32, 38, 20, title, weight=800))
        parts.append(text(32, 59, 11.5, subtitle, fill=COLORS["muted"]))

        pitch = 37
        box_w = 33
        x0 = 32
        top = 180
        box_h = 42

        def slot_x(s):
            return x0 + slots.index(s) * pitch

        # Position axis label
        parts.append(text(x0, top - 30, 9.5, pos_label, fill=COLORS["muted"]))

        for s in slots:
            x = slot_x(s)
            if s["hole"]:
                parts.append(
                    f'<rect x="{x}" y="{top}" width="{box_w}" height="{box_h}" rx="4" fill="none" '
                    f'stroke="{COLORS["hole"]}" stroke-width="1.5" stroke-dasharray="4,3"/>'
                )
                parts.append(text(x + box_w / 2, top + box_h / 2 + 4, 10, "·", fill=COLORS["hole"], anchor="middle"))
            else:
                parts.append(
                    f'<rect x="{x}" y="{top}" width="{box_w}" height="{box_h}" rx="4" '
                    f'fill="{COLORS["panel"]}" stroke="{COLORS["grid"]}" stroke-width="1"/>'
                )
                parts.append(text(x + box_w / 2, top + box_h / 2 + 4, 9, s["revenue"], anchor="middle"))
                parts.append(text(x + box_w / 2, top - 8, 8.5, s["pos"], fill=COLORS["muted"], anchor="middle"))
            label1 = abbr[s["month"] - 1]
            label2 = str(s["year"])
            fill = COLORS["hole"] if s["hole"] else COLORS["muted"]
            parts.append(text(x + box_w / 2, top + box_h + 15, 8.5, label1, fill=fill, anchor="middle", weight=600 if s["hole"] else 400))
            parts.append(text(x + box_w / 2, top + box_h + 27, 8.5, label2, fill=fill, anchor="middle"))
            if s["hole"]:
                parts.append(text(x + box_w / 2, top + box_h + 39, 8, missing, fill=COLORS["hole"], anchor="middle", weight=600))

        # Arc: LAG row positions (above the boxes).
        x_start = slot_x(jun2026) + box_w / 2
        x_end = slot_x(may2025) + box_w / 2
        parts.append(
            f'<path d="M {x_start} {top - 24} C {x_start - 30} {top - 92}, {x_end + 30} {top - 92}, {x_end} {top - 24}" '
            f'fill="none" stroke="{COLORS["amber"]}" stroke-width="2.2" marker-end="url(#arrowLag)"/>'
        )
        mid_x = (x_start + x_end) / 2
        parts.append(text(mid_x, top - 88, 10, lag_note1, fill=COLORS["amber"], weight=700, anchor="middle"))
        parts.append(text(mid_x, top - 74, 10, lag_note2, fill=COLORS["amber"], weight=700, anchor="middle"))

        # Arc: calendar question (below the boxes).
        y_base = top + box_h + 48
        x_hole = slot_x(hole) + box_w / 2
        parts.append(
            f'<path d="M {x_start} {y_base + 8} C {x_start - 40} {y_base + 58}, {x_hole + 40} {y_base + 58}, {x_hole} {y_base + 8}" '
            f'fill="none" stroke="{COLORS["blue"]}" stroke-width="2.2" marker-end="url(#arrowCal)"/>'
        )
        parts.append(text(mid_x, y_base + 62, 10, cal_note1, fill=COLORS["blue"], weight=700, anchor="middle"))
        parts.append(text(mid_x, y_base + 76, 10, cal_note2, fill=COLORS["blue"], weight=700, anchor="middle"))

        defs = (
            '<defs>'
            '<marker id="arrowLag" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">'
            f'<path d="M0,0 L6,3 L0,6 z" fill="{COLORS["amber"]}"/></marker>'
            '<marker id="arrowCal" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">'
            f'<path d="M0,0 L6,3 L0,6 z" fill="{COLORS["blue"]}"/></marker>'
            '</defs>'
        )
        parts.insert(2, defs)
        parts.append(text(32, height - 12, 9.5, source, fill=COLORS["muted"]))

    return "\n".join(parts) + "\n</svg>\n", width, height


# ---------------------------------------------------------------------------
# Chart 3: index scaling benchmark
# ---------------------------------------------------------------------------

def scaling_chart(data: dict, lang: str, mobile: bool) -> tuple[str, int, int]:
    rows = data["results"]
    if lang == "es":
        title = "El índice no se degrada con la escala" if mobile else "El índice no se degrada al crecer la tabla"
        subtitle = (
            "PostgreSQL 16.16 · mediana de 5 ejecuciones EXPLAIN ANALYZE tras 2 calentamientos · 2026-12-24"
            if not mobile
            else "PostgreSQL 16.16 · mediana de 5 ejecuciones · 2026-12-24"
        )
        no_index = "sin índice"
        indexed = "con índice compuesto"
        x_label = "filas en la tabla (escala log)"
        y_label = "ms de ejecución (log)"
        flat_note = "plano: 0,12–0,13 ms en toda escala"
        grows_note = "crece con la tabla"
        speedup_note = "253×"
        source = "Fuente: results/scaling/scaling.json · harness/run_scaling.py · contenedor postgres:16.16"
    else:
        title = "The index doesn't degrade with scale" if mobile else "The index doesn't degrade as the table grows"
        subtitle = (
            "PostgreSQL 16.16 · median of 5 EXPLAIN ANALYZE runs after 2 warmups · 2026-12-24"
            if not mobile
            else "PostgreSQL 16.16 · median of 5 runs · 2026-12-24"
        )
        no_index = "no index"
        indexed = "composite index"
        x_label = "rows in the table (log scale)"
        y_label = "execution ms (log)"
        flat_note = "flat: 0.12–0.13 ms at every scale"
        grows_note = "grows with the table"
        speedup_note = "253×"
        source = "Source: results/scaling/scaling.json · harness/run_scaling.py · postgres:16.16 container"

    width, height = (430, 500) if mobile else (760, 470)
    left = 58 if mobile else 68
    right = width - (26 if mobile else 36)
    top = 116 if mobile else 118
    bottom = height - 84

    min_x, max_x = math.log10(8_000), math.log10(1_300_000)
    min_y, max_y = math.log10(0.08), math.log10(60)

    def xs(v):
        return left + (math.log10(v) - min_x) / (max_x - min_x) * (right - left)

    def ys(v):
        return bottom - (math.log10(v) - min_y) / (max_y - min_y) * (bottom - top)

    parts = svg_open(width, height)
    parts.append(text(26 if mobile else 32, 40, 19 if mobile else 22, title, weight=800))
    parts.append(text(26 if mobile else 32, 62, 10.5 if mobile else 12.5, subtitle, fill=COLORS["muted"]))

    legend_y = 88
    legend_x = 26 if mobile else 420
    parts.append(f'<rect x="{legend_x}" y="{legend_y - 10}" width="12" height="12" rx="2" fill="{COLORS["amber"]}"/>')
    parts.append(text(legend_x + 17, legend_y + 1, 11, no_index, fill=COLORS["muted"], weight=600))
    x2 = legend_x + (84 if lang == "en" else 78)
    parts.append(f'<rect x="{x2}" y="{legend_y - 10}" width="12" height="12" rx="2" fill="{COLORS["blue"]}"/>')
    parts.append(text(x2 + 17, legend_y + 1, 11, indexed, fill=COLORS["muted"], weight=600))

    # Grid + axes
    for tick in [10_000, 100_000, 1_000_000]:
        x = xs(tick)
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{bottom}" stroke="{COLORS["grid"]}" stroke-width="1"/>')
        label = f"{tick // 1000}k" if tick < 1_000_000 else "1M"
        parts.append(text(x, bottom + 18, 10.5, label, fill=COLORS["muted"], anchor="middle"))
    for tick in [0.1, 1, 10]:
        y = ys(tick)
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{right}" y2="{y:.1f}" stroke="{COLORS["grid"]}" stroke-width="1"/>')
        label = fmt_num(tick, lang)
        parts.append(text(left - 8, y + 4, 10.5, f"{label}", fill=COLORS["muted"], anchor="end"))
    parts.append(f'<line x1="{left}" y1="{bottom}" x2="{right}" y2="{bottom}" stroke="{COLORS["muted"]}" stroke-width="1.2"/>')
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{bottom}" stroke="{COLORS["muted"]}" stroke-width="1.2"/>')
    parts.append(text((left + right) / 2, bottom + 38, 10, x_label, fill=COLORS["muted"], anchor="middle"))
    parts.append(
        f'<text x="16" y="{(top + bottom) / 2}" font-family="{FONT}" font-size="10" fill="{COLORS["muted"]}" '
        f'text-anchor="middle" transform="rotate(-90 16 {(top + bottom) / 2})">{escape(y_label)}</text>'
    )

    # Series
    for key, color in (("no_index", COLORS["amber"]), ("indexed", COLORS["blue"])):
        points = [(xs(r["table_rows"]), ys(r[key]["median_ms"])) for r in rows]
        path = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in points)
        parts.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="2.4"/>')
        for r, (x, y) in zip(rows, points):
            for run_ms in r[key]["runs"]:
                parts.append(f'<circle cx="{x:.1f}" cy="{ys(run_ms):.1f}" r="2" fill="{color}" opacity="0.3"/>')
            parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{color}"/>')
            parts.append(
                text(x, y - 10, 10, fmt_num(r[key]["median_ms"], lang), fill=color, weight=700, anchor="middle")
            )

    # Annotations
    idx_1m = rows[-1]["indexed"]["median_ms"]
    ni_1m = rows[-1]["no_index"]["median_ms"]
    parts.append(text(xs(1_000_000) - 4, ys(0.24), 10, flat_note, fill=COLORS["blue"], anchor="end", weight=600))
    if mobile:
        parts.append(text(xs(100_000), ys(rows[1]["no_index"]["median_ms"]) + 24, 10, grows_note, fill=COLORS["amber"], anchor="middle", weight=600))
    else:
        parts.append(text(xs(500_000) + 8, ys(rows[2]["no_index"]["median_ms"]) - 26, 10, grows_note, fill=COLORS["amber"], anchor="middle", weight=600))
    parts.append(text(xs(1_000_000) - 4, (ys(ni_1m) + ys(idx_1m)) / 2, 13, speedup_note, weight=800, anchor="end"))
    parts.append(text(26 if mobile else 32, height - 14, 9, source, fill=COLORS["muted"]))
    return "\n".join(parts) + "\n</svg>\n", width, height


def main() -> int:
    scaling = json.loads((RESULTS / "scaling" / "scaling.json").read_text(encoding="utf-8"))
    outputs = {}
    for lang in ("en", "es"):
        suffix = "" if lang == "en" else ".es"
        svg, w, h = frame_diagram(lang, mobile=False)
        outputs[f"sql-window-frame-peers{suffix}.svg"] = svg
        svg, w, h = frame_diagram(lang, mobile=True)
        outputs[f"sql-window-frame-peers-mobile{suffix}.svg"] = svg
        svg, w, h = lag_diagram(lang, mobile=False)
        outputs[f"sql-window-lag-calendar{suffix}.svg"] = svg
        svg, w, h = lag_diagram(lang, mobile=True)
        outputs[f"sql-window-lag-calendar-mobile{suffix}.svg"] = svg
        svg, w, h = scaling_chart(scaling, lang, mobile=False)
        outputs[f"sql-window-index-scaling{suffix}.svg"] = svg
        svg, w, h = scaling_chart(scaling, lang, mobile=True)
        outputs[f"sql-window-index-scaling-mobile{suffix}.svg"] = svg
    for name, svg in outputs.items():
        (RESULTS / name).write_text(svg, encoding="utf-8", newline="\n")
    print(f"generate_visuals: wrote {len(outputs)} SVGs to results/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
