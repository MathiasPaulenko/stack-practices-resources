import argparse
import json
import math
from html import escape
from pathlib import Path

FONT = "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
MONO = "ui-monospace, SFMono-Regular, Consolas, 'Liberation Mono', monospace"
INK = "#172033"
MUTED = "#617086"
LINE = "#d9e1ec"
SUCCESS = "#047857"
FAILURE = "#dc2626"
CARD = "#f8fafc"

TEXTS = {
    "en": {
        "title": "How the recursion ladder fails",
        "mobile_title": "Recursion failure ladder",
        "subtitle": "Each marker is an independent evaluation of a left-leaning Add tree at that depth.",
        "success": "evaluation completed",
        "failure": "runtime failure",
        "first_failure": "first failure",
        "axis": "nested Add nodes (log scale)",
        "recorded": "Recorded",
        "caveat": "Robustness probe, not a portable stack limit or speed comparison.",
        "mobile_caveat": "Not a stack-limit constant or speed comparison.",
        "dataset": "Dataset",
    },
    "es": {
        "title": "Cómo falla la escalera de recursión",
        "mobile_title": "Escalera de fallos",
        "subtitle": "Cada marca es una evaluación independiente de un árbol Add inclinado a la izquierda en esa profundidad.",
        "success": "evaluación completada",
        "failure": "fallo del runtime",
        "first_failure": "primer fallo",
        "axis": "nodos Add anidados (escala log)",
        "recorded": "Registrado",
        "caveat": "Sonda de robustez, no un límite portable de pila ni una comparación de velocidad.",
        "mobile_caveat": "No es un límite portable de pila ni una medida de velocidad.",
        "dataset": "Dataset",
    },
}


def text(x, y, value, size=13, fill=INK, weight=400, anchor="middle", family=FONT):
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
        f'text-anchor="{anchor}" font-weight="{weight}" font-family="{family}">{escape(str(value))}</text>'
    )


def format_depth(depth):
    if depth >= 1000:
        return f"{depth // 1000}k"
    return str(depth)


def wrap_words(value, max_chars):
    lines = []
    current = ""
    for word in value.split():
        candidate = f"{current} {word}".strip()
        if current and len(candidate) > max_chars:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def x_positions(depths, left, right):
    minimum = math.log2(min(depths))
    maximum = math.log2(max(depths))
    return {
        depth: left + ((math.log2(depth) - minimum) / (maximum - minimum)) * (right - left)
        for depth in depths
    }


def marker(x, y, outcome, radius=8):
    color = SUCCESS if outcome == "success" else FAILURE
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{color}"/>'


def legend(x, y, labels):
    return "".join([
        marker(x, y - 4, "success", 6),
        text(x + 13, y, labels["success"], 11, MUTED, 400, "start"),
        marker(x + 176, y - 4, "failure", 6),
        text(x + 189, y, labels["failure"], 11, MUTED, 400, "start"),
    ])


def footer_lines(data, labels):
    environment = data["environment"]
    measured_at = data["methodology"]["measuredAt"]
    return [
        f"{labels['recorded']} {measured_at} · {environment['python']} · Node.js {environment['node']} · {environment['javac']}",
        f"{labels['caveat']} {labels['dataset']}: outputs/recursion-depth-ladder.json",
    ]


def desktop(data, labels):
    width, height = 980, 520
    depths = data["methodology"]["depths"]
    left, right = 210, 920
    positions = x_positions(depths, left, right)
    rows_y = [150, 240, 330]
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(40, 40, labels["title"], 23, INK, 700, "start"),
        text(40, 66, labels["subtitle"], 13, MUTED, 400, "start"),
        legend(650, 39, labels),
    ]

    for depth, x in positions.items():
        out.append(f'<line x1="{x:.1f}" y1="108" x2="{x:.1f}" y2="386" stroke="{LINE}" stroke-width="1"/>')
        out.append(text(x, 416, format_depth(depth), 10, MUTED, 400, family=MONO))
    out.append(text((left + right) / 2, 447, labels["axis"], 11, MUTED, 500))

    for runtime, y in zip(data["runtimes"], rows_y):
        version_key = "node" if runtime["id"] == "javascript" else "javac" if runtime["id"] == "java" else "python"
        out.append(text(40, y + 4, runtime["label"], 14, INK, 700, "start"))
        out.append(text(40, y + 23, data["environment"][version_key], 10, MUTED, 400, "start", MONO))
        out.append(text(40, y + 43, f"{labels['first_failure']}: {runtime['firstFailure']}", 11, INK, 500, "start"))
        out.append(text(40, y + 60, runtime["errorType"], 10, FAILURE, 500, "start", MONO))
        out.append(f'<line x1="{left}" y1="{y}" x2="{right}" y2="{y}" stroke="{LINE}" stroke-width="2"/>')
        for entry in runtime["depths"]:
            x = positions[entry["depth"]]
            out.append(marker(x, y, entry["outcome"]))
            if entry["depth"] == runtime["firstFailure"]:
                out.append(f'<circle cx="{x:.1f}" cy="{y}" r="13" fill="none" stroke="{FAILURE}" stroke-width="2"/>')
                out.append(text(x, y - 23, format_depth(entry["depth"]), 11, FAILURE, 700, family=MONO))

    footer = footer_lines(data, labels)
    out.append(text(490, 484, footer[0], 10, MUTED, 400))
    out.append(text(490, 502, footer[1], 10, MUTED, 400))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def mobile(data, labels):
    width, height = 320, 594
    depths = data["methodology"]["depths"]
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
        text(16, 32, labels["mobile_title"], 17, INK, 700, "start"),
    ]

    for line_index, line in enumerate(wrap_words(labels["subtitle"], 43)):
        out.append(text(16, 52 + line_index * 14, line, 10, MUTED, 400, "start"))
    out.append(marker(22, 101, "success", 5))
    out.append(text(33, 105, labels["success"], 9.5, MUTED, 400, "start"))
    out.append(marker(170, 101, "failure", 5))
    out.append(text(181, 105, labels["failure"], 9.5, MUTED, 400, "start"))

    for index, runtime in enumerate(data["runtimes"]):
        y = 126 + index * 130
        left, right = 38, 288
        positions = x_positions(depths, left, right)
        line_y = y + 68
        version_key = "node" if runtime["id"] == "javascript" else "javac" if runtime["id"] == "java" else "python"
        out.append(f'<rect x="14" y="{y}" width="292" height="112" rx="10" fill="{CARD}" stroke="{LINE}"/>')
        out.append(text(30, y + 22, runtime["label"], 12.5, INK, 700, "start"))
        out.append(text(290, y + 22, data["environment"][version_key], 8.5, MUTED, 400, "end", MONO))
        out.append(text(30, y + 41, f"{labels['first_failure']}: {runtime['firstFailure']} · {runtime['errorType']}", 9.5, FAILURE, 500, "start"))
        out.append(f'<line x1="{left}" y1="{line_y}" x2="{right}" y2="{line_y}" stroke="{LINE}" stroke-width="2"/>')
        for entry in runtime["depths"]:
            x = positions[entry["depth"]]
            out.append(marker(x, line_y, entry["outcome"], 4.5))
            if entry["depth"] == runtime["firstFailure"]:
                out.append(f'<circle cx="{x:.1f}" cy="{line_y}" r="8" fill="none" stroke="{FAILURE}" stroke-width="1.8"/>')
        for depth, x in positions.items():
            out.append(text(x, y + 94, format_depth(depth), 8.2, MUTED, 400, family=MONO))

    measured_at = data["methodology"]["measuredAt"]
    mobile_footer = [
        f"{labels['recorded']} {measured_at}",
        labels["mobile_caveat"],
        f"{labels['dataset']}: outputs/recursion-depth-ladder.json",
    ]
    out.append(text(160, 518, labels["axis"], 9.5, MUTED, 500))
    for line_index, line in enumerate(mobile_footer):
        out.append(text(160, 540 + line_index * 17, line, 9.2, MUTED, 400))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Generate localized recursion-ladder SVGs.")
    parser.add_argument("output_dir", type=Path, help="Directory that receives the four SVG files")
    args = parser.parse_args()

    data_path = Path(__file__).resolve().parent / "outputs" / "recursion-depth-ladder.json"
    data = json.loads(data_path.read_text(encoding="utf-8"))
    out_dir = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    outputs = {
        "interpreter-recursion-ladder.svg": desktop(data, TEXTS["en"]),
        "interpreter-recursion-ladder.es.svg": desktop(data, TEXTS["es"]),
        "interpreter-recursion-ladder-mobile.svg": mobile(data, TEXTS["en"]),
        "interpreter-recursion-ladder-mobile.es.svg": mobile(data, TEXTS["es"]),
    }
    for name, content in outputs.items():
        (out_dir / name).write_text(content, encoding="utf-8")
    print("wrote interpreter recursion ladder SVGs")


if __name__ == "__main__":
    main()
