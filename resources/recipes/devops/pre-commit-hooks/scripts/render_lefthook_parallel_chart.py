import json
import math
from html import escape

from lab_common import RESULTS
from render_benchmark_chart import fmt, text

MODES = ["serial", "parallel"]
META = {
    "serial": {"color": "#6941c6", "en": "serial", "es": "en serie"},
    "parallel": {"color": "#0e9384", "en": "parallel", "es": "en paralelo"},
}
COUNTS = [1, 5, 50]


def load():
    payload = json.loads((RESULTS / "lefthook-parallel-benchmark.json").read_text(encoding="utf-8"))
    rows = {}
    for row in payload["rows"]:
        rows[(row["mode"], row["files"])] = row
    return payload, rows


def count_label(count, es):
    if es:
        return f"{count} archivo" + ("s" if count != 1 else "")
    return f"{count} file" + ("s" if count != 1 else "")


def improvement(rows, count):
    serial = rows[("serial", count)]["medianSeconds"]
    parallel = rows[("parallel", count)]["medianSeconds"]
    return (serial - parallel) / serial * 100


def desktop(lang):
    payload, rows = load()
    es = lang == "es"
    width, height = 900, 360
    left, right, top = 190, 52, 112
    plot_w = width - left - right
    max_value = math.ceil(max(row["maxSeconds"] for row in rows.values()) * 2) / 2
    title = "lefthook paralelo con checks de solo lectura" if es else "Parallel lefthook with read-only checks"
    subtitle = (
        f"Mediana de git commit · eslint sin --fix + prettier --check · medido {payload['methodology']['measuredAt']}"
        if es
        else f"Median git commit · eslint without --fix + prettier --check · measured {payload['methodology']['measuredAt']}"
    )
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(24, 34, title, 20, "#172033", "700"),
        text(24, 56, subtitle, 12.5),
    ]
    lx = width - 240
    for index, mode in enumerate(MODES):
        x = lx + index * 105
        parts.append(f'<rect x="{x}" y="23" width="10" height="10" rx="2" fill="{META[mode]["color"]}"/>')
        parts.append(text(x + 15, 32, META[mode][lang], 11.5))
    for tick in range(5):
        value = max_value * tick / 4
        x = left + (value / max_value) * plot_w
        parts.append(f'<line x1="{x:.1f}" y1="{top-18}" x2="{x:.1f}" y2="{height-62}" stroke="#e6ebf2"/>')
        parts.append(text(x, height - 42, fmt(value), 10.5, "#667085", anchor="middle"))
    y = top
    for count in COUNTS:
        parts.append(text(24, y + 25, count_label(count, es), 12.5, "#24314a", "700"))
        delta = improvement(rows, count)
        parts.append(text(24, y + 43, f"−{delta:.0f}% " + ("vs serie" if es else "vs serial"), 10.5, "#0e9384", "650"))
        for index, mode in enumerate(MODES):
            row = rows[(mode, count)]
            value = row["medianSeconds"]
            bar_y = y + index * 24
            bar_w = (value / max_value) * plot_w
            min_x = left + (row["minSeconds"] / max_value) * plot_w
            max_x = left + (row["maxSeconds"] / max_value) * plot_w
            parts.append(f'<line x1="{min_x:.1f}" y1="{bar_y+8}" x2="{max_x:.1f}" y2="{bar_y+8}" stroke="{META[mode]["color"]}" stroke-width="2" opacity="0.36"/>')
            parts.append(f'<rect x="{left}" y="{bar_y}" width="{bar_w:.1f}" height="16" rx="4" fill="{META[mode]["color"]}" opacity="0.9"/>')
            parts.append(text(left + bar_w + 8, bar_y + 12, fmt(value), 10.5, "#24314a", "650"))
        y += 73
    parts.append(text(width - right, height - 22, "segundos" if es else "seconds", 10.5, "#667085", anchor="end"))
    footer = f"n={payload['methodology']['runs']} por celda · preparación/reset excluidos" if es else f"n={payload['methodology']['runs']} per cell · prepare/reset excluded"
    parts.append(text(24, height - 22, footer, 10.5, "#667085"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def mobile(lang):
    payload, rows = load()
    es = lang == "es"
    width = 390
    height = 520
    left, right = 112, 52
    plot_w = width - left - right
    max_value = math.ceil(max(row["maxSeconds"] for row in rows.values()) * 2) / 2
    title = "lefthook paralelo" if es else "Parallel lefthook"
    subtitle = "checks de solo lectura" if es else "read-only checks"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(18, 31, title, 18, "#172033", "700"),
        text(18, 52, subtitle, 11.5),
    ]
    y = 94
    for count in COUNTS:
        parts.append(text(18, y, count_label(count, es), 12.5, "#24314a", "700"))
        y += 22
        for mode in MODES:
            row = rows[(mode, count)]
            value = row["medianSeconds"]
            bar_w = (value / max_value) * plot_w
            parts.append(text(18, y + 12, META[mode][lang], 10.5, "#344054"))
            parts.append(f'<rect x="{left}" y="{y}" width="{bar_w:.1f}" height="15" rx="4" fill="{META[mode]["color"]}" opacity="0.9"/>')
            parts.append(text(left + bar_w + 7, y + 12, fmt(value), 10.5, "#24314a", "650"))
            y += 30
        delta = improvement(rows, count)
        parts.append(text(18, y + 10, f"−{delta:.0f}% " + ("en paralelo" if es else "parallel"), 10.5, "#0e9384", "650"))
        y += 42
    scale_y = height - 58
    for tick in range(5):
        value = max_value * tick / 4
        x = left + (value / max_value) * plot_w
        parts.append(f'<line x1="{x:.1f}" y1="{scale_y-8}" x2="{x:.1f}" y2="{scale_y+8}" stroke="#d0d5dd"/>')
        parts.append(text(x, scale_y + 23, fmt(value), 9.5, "#667085", anchor="middle"))
    parts.append(text(18, height - 18, f"n={payload['methodology']['runs']} · " + ("segundos" if es else "seconds"), 10, "#667085"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    outputs = {
        "lefthook-parallel-benchmark-en.svg": desktop("en"),
        "lefthook-parallel-benchmark-es.svg": desktop("es"),
        "lefthook-parallel-benchmark-en-mobile.svg": mobile("en"),
        "lefthook-parallel-benchmark-es-mobile.svg": mobile("es"),
    }
    for name, content in outputs.items():
        (RESULTS / name).write_text(content, encoding="utf-8")
    print("parallel-charts=" + ",".join(outputs))


if __name__ == "__main__":
    main()
