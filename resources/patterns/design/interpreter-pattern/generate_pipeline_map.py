import argparse
from html import escape
from pathlib import Path

FONT = "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
MONO = "ui-monospace, SFMono-Regular, Consolas, 'Liberation Mono', monospace"
INK = "#172033"
MUTED = "#617086"
LINE = "#d9e1ec"
BLUE = "#2563eb"
BLUE_SOFT = "#eff6ff"
ORANGE = "#d97706"
ORANGE_SOFT = "#fff7ed"
SLATE_SOFT = "#f8fafc"

ROWS_EN = [
    {
        "name": "GoF object interpreter",
        "input": ["hand-built or", "parsed text"],
        "representation": ["object AST", "Add(Number, Variable)"],
        "execution": ["distributed evaluation", "interpret(context)"],
        "boundary": ["the evaluation", "is the pattern"],
        "tone": "blue",
    },
    {
        "name": "Data-as-AST",
        "input": ["JSON rule"],
        "representation": ["nested data", "{\"and\": [...]}"],
        "execution": ["evaluator library", "apply(rule, data)"],
        "boundary": ["semantics only;", "no node classes"],
        "tone": "orange",
    },
    {
        "name": "Compile + engine",
        "input": ["regex or", "Python source"],
        "representation": ["compiled artifact", "Pattern / code object"],
        "execution": ["engine or VM", "Matcher / runtime"],
        "boundary": ["outside GoF:", "compilation decides"],
        "tone": "slate",
    },
    {
        "name": "Generated parser",
        "input": ["grammar + text"],
        "representation": ["generated parse tree"],
        "execution": ["listener / visitor", "application code"],
        "boundary": ["interpreting starts", "after parsing"],
        "tone": "slate",
    },
]

ROWS_ES = [
    {
        "name": "Intérprete GoF de objetos",
        "input": ["texto parseado o", "árbol construido a mano"],
        "representation": ["AST de objetos", "Add(Number, Variable)"],
        "execution": ["evaluación distribuida", "interpret(context)"],
        "boundary": ["la evaluación", "es el patrón"],
        "tone": "blue",
    },
    {
        "name": "Datos como AST",
        "input": ["regla JSON"],
        "representation": ["datos anidados", "{\"and\": [...]}"],
        "execution": ["librería evaluadora", "apply(rule, data)"],
        "boundary": ["solo la semántica;", "sin clases de nodo"],
        "tone": "orange",
    },
    {
        "name": "Compilación + motor",
        "input": ["regex o", "fuente Python"],
        "representation": ["artefacto compilado", "Pattern / code object"],
        "execution": ["motor o VM", "Matcher / runtime"],
        "boundary": ["fuera del GoF:", "manda la compilación"],
        "tone": "slate",
    },
    {
        "name": "Parser generado",
        "input": ["gramática + texto"],
        "representation": ["parse tree generado"],
        "execution": ["listener / visitor", "código de aplicación"],
        "boundary": ["interpretar empieza", "después del parsing"],
        "tone": "slate",
    },
]

TEXTS = {
    "en": {
        "title": "Four pipelines people call “interpreting”",
        "subtitle": "The representation alone does not tell you where evaluation happens.",
        "columns": ["Architecture", "Input", "Representation", "Executor", "Where GoF sits"],
        "footer": "Only the first row keeps both the grammar nodes and evaluation inside application-level expression objects.",
    },
    "es": {
        "title": "Cuatro formas de «interpretar»",
        "subtitle": "La representación por sí sola no dice dónde ocurre la evaluación.",
        "columns": ["Arquitectura", "Entrada", "Representación", "Ejecutor", "Dónde queda GoF"],
        "footer": "Solo la primera fila mantiene los nodos de la gramática y la evaluación dentro de objetos de expresión de la aplicación.",
    },
}


def text(x, y, value, size=13, fill=INK, weight=400, anchor="middle", family=FONT):
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
        f'text-anchor="{anchor}" font-weight="{weight}" font-family="{family}">{escape(value)}</text>'
    )


def multiline(x, y, lines, size=12, fill=INK, weight=400, family=FONT, line_height=17):
    parts = []
    for index, line in enumerate(lines):
        parts.append(text(x, y + index * line_height, line, size, fill, weight, family=family))
    return "".join(parts)


def lane_colors(tone):
    if tone == "blue":
        return BLUE_SOFT, BLUE
    if tone == "orange":
        return ORANGE_SOFT, ORANGE
    return SLATE_SOFT, "#64748b"


def desktop(rows, labels):
    width, height = 1100, 620
    columns = [
        (32, 170),
        (220, 160),
        (400, 230),
        (650, 210),
        (880, 180),
    ]
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        '<defs><marker id="arrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto" markerUnits="strokeWidth"><path d="M0,0 L0,6 L9,3 z" fill="#64748b"/></marker></defs>',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(44, 40, labels["title"], 24, INK, 700, "start"),
        text(44, 66, labels["subtitle"], 13, MUTED, 400, "start"),
    ]
    for (x, w), label in zip(columns, labels["columns"]):
        out.append(text(x + w / 2, 91, label, 12, MUTED, 650))
    for row_index, row in enumerate(rows):
        y = 108 + row_index * 115
        fill, stroke = lane_colors(row["tone"])
        cells = [
            [row["name"]],
            row["input"],
            row["representation"],
            row["execution"],
            row["boundary"],
        ]
        for col_index, ((x, w), lines) in enumerate(zip(columns, cells)):
            cell_fill = fill if col_index in (0, 4) else "#ffffff"
            out.append(f'<rect x="{x}" y="{y}" width="{w}" height="90" rx="10" fill="{cell_fill}" stroke="{stroke if col_index in (0, 4) else LINE}"/>')
            if col_index == 0:
                out.append(multiline(x + w / 2, y + 43, lines, 13, INK, 700, FONT, 17))
            elif col_index == 2 and len(lines) > 1:
                out.append(text(x + w / 2, y + 36, lines[0], 12, INK, 500))
                out.append(text(x + w / 2, y + 58, lines[1], 11, MUTED, 400, family=MONO))
            else:
                start_y = y + (43 if len(lines) == 1 else 36)
                for line_index, line in enumerate(lines):
                    family = MONO if "(" in line or "{" in line or "/" in line else FONT
                    out.append(text(x + w / 2, start_y + line_index * 18, line, 11 if family == MONO else 12, INK if line_index == 0 else MUTED, 500 if line_index == 0 else 400, family=family))
        for arrow_x in (204, 382, 632, 862):
            out.append(f'<line x1="{arrow_x}" y1="{y + 45}" x2="{arrow_x + 14}" y2="{y + 45}" stroke="#64748b" stroke-width="1.8" marker-end="url(#arrow)"/>')
    out.append(text(550, 588, labels["footer"], 12, MUTED, 400))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def mobile(rows, labels):
    width, height = 420, 920
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(24, 38, labels["title"], 20, INK, 700, "start"),
        text(24, 64, labels["subtitle"], 12, MUTED, 400, "start"),
    ]
    field_labels = labels["columns"][1:]
    for row_index, row in enumerate(rows):
        y = 94 + row_index * 198
        fill, stroke = lane_colors(row["tone"])
        out.append(f'<rect x="20" y="{y}" width="380" height="178" rx="12" fill="#ffffff" stroke="{LINE}"/>')
        out.append(f'<rect x="20" y="{y}" width="8" height="178" rx="4" fill="{stroke}"/>')
        out.append(text(42, y + 28, row["name"], 14, INK, 700, "start"))
        values = [
            " · ".join(row["input"]),
            " · ".join(row["representation"]),
            " · ".join(row["execution"]),
            " · ".join(row["boundary"]),
        ]
        for field_index, (field, value) in enumerate(zip(field_labels, values)):
            line_y = y + 57 + field_index * 29
            out.append(text(42, line_y, field, 10, MUTED, 700, "start"))
            out.append(text(146, line_y, value, 11, INK, 450, "start", MONO if "(" in value or "{" in value or "/" in value else FONT))
    footer_words = labels["footer"].split()
    split_at = len(footer_words) // 2
    out.append(text(210, 890, " ".join(footer_words[:split_at]), 10, MUTED, 400))
    out.append(text(210, 906, " ".join(footer_words[split_at:]), 10, MUTED, 400))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Generate localized interpreter pipeline SVGs.")
    parser.add_argument("output_dir", type=Path, help="Directory that receives the four SVG files")
    args = parser.parse_args()
    out_dir = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "interpreter-evaluation-pipelines.svg").write_text(desktop(ROWS_EN, TEXTS["en"]), encoding="utf-8")
    (out_dir / "interpreter-evaluation-pipelines.es.svg").write_text(desktop(ROWS_ES, TEXTS["es"]), encoding="utf-8")
    (out_dir / "interpreter-evaluation-pipelines-mobile.svg").write_text(mobile(ROWS_EN, TEXTS["en"]), encoding="utf-8")
    (out_dir / "interpreter-evaluation-pipelines-mobile.es.svg").write_text(mobile(ROWS_ES, TEXTS["es"]), encoding="utf-8")
    print("wrote interpreter evaluation pipeline SVGs")


if __name__ == "__main__":
    main()
