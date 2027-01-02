import json
import math
import textwrap
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
EVIDENCE = ROOT / "evidence"

COLORS = {
    "ink": "#172033",
    "muted": "#5d6b82",
    "grid": "#d8e0ea",
    "panel": "#f8fafc",
    "copy": "#ea580c",
    "copy_soft": "#fff7ed",
    "reference": "#64748b",
}

TEXT = {
    "en": {
        "title": "Defensive copies scale with result size",
        "subtitle": "Median wall time per memoized hit for deterministic JSON-like object graphs. Copy hit clones before returning; reference hit returns the cached object.",
        "copy": "copy hit",
        "reference": "reference hit",
        "footer": "Source: evidence/copy-cost.json · measured {date} · marker median of 7 samples, whisker min–max. Java used JMH 1.37. Independent y scale per panel: compare growth within each runtime, not runtimes against each other.",
        "desc": "Small multiples chart showing that defensive-copy hit cost grows as payload size grows in Python, JavaScript, and Java.",
        "python": "Python · deepcopy",
        "node": "JavaScript · structuredClone",
        "java": "Java · object-graph copy",
    },
    "es": {
        "title": "Las copias defensivas escalan con el tamaño del resultado",
        "subtitle": "Tiempo mediano por hit memoizado para grafos de objetos deterministas tipo JSON. El hit con copia clona antes de devolver; el de referencia devuelve el objeto cacheado.",
        "copy": "hit con copia",
        "reference": "hit por referencia",
        "footer": "Fuente: evidence/copy-cost.json · medido el {date} · marca con la mediana de 7 muestras, barra min–max. Java usó JMH 1.37. Escala Y independiente por panel: compara el crecimiento dentro de cada runtime, no unos runtimes contra otros.",
        "desc": "Gráfico de paneles pequeños que muestra cómo el coste del hit con copia defensiva crece al crecer el payload en Python, JavaScript y Java.",
        "python": "Python · deepcopy",
        "node": "JavaScript · structuredClone",
        "java": "Java · copia del grafo",
    },
}

RUNTIMES = ("python", "node", "java")
SIZES = ("small", "medium", "large")


def svg_text(x, y, value, size=12, color=None, weight=400, anchor="start"):
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="Inter, Arial, sans-serif" '
        f'font-size="{size}" font-weight="{weight}" fill="{color or COLORS["ink"]}" '
        f'text-anchor="{anchor}">{escape(value)}</text>'
    )


def multiline(parts, x, y, value, width_chars, size, color=None, line_height=None, weight=400, anchor="start"):
    line_height = line_height or size * 1.32
    for line in textwrap.wrap(value, width=width_chars, break_long_words=False, break_on_hyphens=False):
        parts.append(svg_text(x, y, line, size=size, color=color, weight=weight, anchor=anchor))
        y += line_height
    return y


def decimal(value, lang):
    rendered = f"{value:.1f}".rstrip("0").rstrip(".")
    return rendered.replace(".", ",") if lang == "es" else rendered


def format_duration(ns, lang):
    if ns < 1000:
        return f"{round(ns)} ns"
    if ns < 1_000_000:
        return decimal(ns / 1000, lang) + " µs"
    return decimal(ns / 1_000_000, lang) + " ms"


def format_kib(value, lang):
    return decimal(value / 1024, lang) + " KiB"


def nice_ceiling(value):
    exponent = math.floor(math.log10(value))
    base = 10 ** exponent
    for multiple in (1, 1.5, 2, 3, 4, 5, 6, 8, 10):
        if value <= multiple * base:
            return multiple * base
    return 10 * base


def legend(parts, x, y, lang, mobile):
    label_copy = TEXT[lang]["copy"]
    label_reference = TEXT[lang]["reference"]
    parts.append(f'<rect x="{x}" y="{y - 10}" width="11" height="11" rx="3" fill="{COLORS["copy"]}"/>')
    parts.append(svg_text(x + 16, y, label_copy, size=10.5, color=COLORS["muted"]))
    x += 16 + len(label_copy) * 6.1 + 22
    parts.append(f'<rect x="{x}" y="{y - 10}" width="11" height="11" rx="3" fill="{COLORS["reference"]}"/>')
    parts.append(svg_text(x + 16, y, label_reference, size=10.5, color=COLORS["muted"]))


def group_measurements(data):
    grouped = {runtime: {} for runtime in RUNTIMES}
    for row in data["measurements"]:
        grouped[row["runtime"]][row["sizeClass"]] = row
    return grouped


def draw_panel(parts, grouped, runtime, lang, x, y, width, height, mobile):
    rows = [grouped[runtime][size] for size in SIZES]
    max_copy = max(row["copy"]["medianNsPerHit"] for row in rows)
    ceiling = nice_ceiling(max_copy)
    plot_left = x + (42 if mobile else 46)
    plot_right = x + width - 14
    plot_top = y + 34
    plot_bottom = y + height - 43

    parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="10" fill="{COLORS["panel"]}"/>')
    parts.append(svg_text(x + 12, y + 21, TEXT[lang][runtime], size=11.8 if mobile else 12.5, weight=700))

    for tick in range(5):
        fraction = tick / 4
        value = ceiling * fraction
        y_pos = plot_bottom - (plot_bottom - plot_top) * fraction
        parts.append(f'<line x1="{plot_left}" y1="{y_pos:.1f}" x2="{plot_right}" y2="{y_pos:.1f}" stroke="{COLORS["grid"]}" stroke-width="1"/>')
        label = "0" if tick == 0 else format_duration(value, lang)
        parts.append(svg_text(plot_left - 6, y_pos + 3, label, size=8.5, color=COLORS["muted"], anchor="end"))

    x_positions = []
    for index, row in enumerate(rows):
        fraction = index / 2
        x_pos = plot_left + 18 + (plot_right - plot_left - 36) * fraction
        x_positions.append(x_pos)
        parts.append(svg_text(x_pos, plot_bottom + 16, format_kib(row["encodedBytes"], lang), size=9, color=COLORS["muted"], anchor="middle"))

    def point(value, x_pos):
        scaled = min(value / ceiling, 1)
        return plot_bottom - (plot_bottom - plot_top) * scaled

    for x_pos, row in zip(x_positions, rows):
        copy_stats = row["copy"]
        y_min = point(copy_stats["minNsPerHit"], x_pos)
        y_max = point(copy_stats["maxNsPerHit"], x_pos)
        parts.append(
            f'<line x1="{x_pos:.1f}" y1="{y_max:.1f}" x2="{x_pos:.1f}" y2="{y_min:.1f}" '
            f'stroke="{COLORS["copy"]}" stroke-width="1.4" stroke-opacity="0.45"/>'
        )
        for y_cap in (y_min, y_max):
            parts.append(
                f'<line x1="{x_pos - 4.5:.1f}" y1="{y_cap:.1f}" x2="{x_pos + 4.5:.1f}" y2="{y_cap:.1f}" '
                f'stroke="{COLORS["copy"]}" stroke-width="1.4" stroke-opacity="0.45"/>'
            )

    for mode, color in (("reference", COLORS["reference"]), ("copy", COLORS["copy"])):
        coordinates = []
        for x_pos, row in zip(x_positions, rows):
            value = row[mode]["medianNsPerHit"]
            coordinates.append((x_pos, point(value, x_pos), value))
        polyline = " ".join(f"{px:.1f},{py:.1f}" for px, py, _ in coordinates)
        parts.append(f'<polyline points="{polyline}" fill="none" stroke="{color}" stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round"/>')
        for px, py, value in coordinates:
            attribute = "copy" if mode == "copy" else "reference"
            parts.append(
                f'<circle cx="{px:.1f}" cy="{py:.1f}" r="4" fill="{color}" '
                f'data-{attribute}-ns="{int(round(value))}"/>'
            )

    for x_pos, row in zip(x_positions, rows):
        value = row["copy"]["medianNsPerHit"]
        label_y = max(plot_top + 4, point(value, x_pos) - 8)
        parts.append(svg_text(x_pos, label_y, format_duration(value, lang), size=9.2, color=COLORS["copy"], weight=700, anchor="middle"))



def wrapped_count(value, width_chars):
    return len(textwrap.wrap(value, width=width_chars, break_long_words=False, break_on_hyphens=False))


def render(lang, mobile, data):
    grouped = group_measurements(data)
    width = 390 if mobile else 920
    panel_width = width - 28 if mobile else 282
    panel_height = 172 if mobile else 250
    gap = 18 if mobile else 22
    footer = TEXT[lang]["footer"].format(date=data["methodology"]["measuredAt"])

    if mobile:
        title_lines = wrapped_count(TEXT[lang]["title"], 45)
        subtitle_lines = wrapped_count(TEXT[lang]["subtitle"], 54)
        footer_lines = wrapped_count(footer, 58)
        title_end = 24 + title_lines * 18
        subtitle_start = title_end + 5
        subtitle_end = subtitle_start + subtitle_lines * 13.5
        legend_y = subtitle_end + 7
        top = legend_y + 18
        content_bottom = top + len(RUNTIMES) * panel_height + (len(RUNTIMES) - 1) * gap
        footer_y = content_bottom + 18
        height = math.ceil(footer_y + footer_lines * 12.2 + 8)
    else:
        top = 92
        footer_y = 372
        height = 420

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(TEXT[lang]["title"])}">',
        f'<title>{escape(TEXT[lang]["title"])}</title>',
        f'<desc>{escape(TEXT[lang]["desc"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]

    if mobile:
        title_bottom = multiline(parts, 14, 24, TEXT[lang]["title"], 45, 15.5, COLORS["ink"], 18, weight=750)
        subtitle_bottom = multiline(parts, 14, title_bottom + 5, TEXT[lang]["subtitle"], 54, 10.7, COLORS["muted"], 13.5)
        legend(parts, 14, subtitle_bottom + 7, lang, mobile)
    else:
        parts.append(svg_text(18, 30, TEXT[lang]["title"], size=20, weight=750))
        parts.append(svg_text(18, 53, TEXT[lang]["subtitle"], size=12.2, color=COLORS["muted"]))
        legend(parts, 18, 78, lang, mobile)

    if mobile:
        y = top
        for runtime in RUNTIMES:
            draw_panel(parts, grouped, runtime, lang, 14, y, panel_width, panel_height, mobile)
            y += panel_height + gap
    else:
        x_positions = (18, 319, 620)
        for runtime, x in zip(RUNTIMES, x_positions):
            draw_panel(parts, grouped, runtime, lang, x, top, panel_width, panel_height, mobile)

    multiline(parts, 18 if not mobile else 14, footer_y, footer, 58 if mobile else 145, 9.4 if mobile else 10, COLORS["muted"], 12.2)
    parts.append('</svg>')
    return "\n".join(parts) + "\n"


def main():
    data = json.loads((EVIDENCE / "copy-cost.json").read_text(encoding="utf-8"))
    for lang in ("en", "es"):
        for mobile in (False, True):
            suffix = "-mobile" if mobile else ""
            path = EVIDENCE / f"memoization-copy-cost{suffix}.{lang}.svg"
            path.write_text(render(lang, mobile, data), encoding="utf-8")
            print(f"wrote {path.name}")


if __name__ == "__main__":
    main()
