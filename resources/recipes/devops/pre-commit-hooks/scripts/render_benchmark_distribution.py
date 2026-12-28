import json
import math
from html import escape

from lab_common import RESULTS
from render_benchmark_chart import MANAGERS, META, fmt, nice_max, text

COUNTS = [1, 5, 50]


def load():
    payload = json.loads((RESULTS / "benchmark.json").read_text(encoding="utf-8"))
    rows = {}
    for row in payload["rows"]:
        if len(row.get("times", [])) != row.get("runs"):
            raise RuntimeError(f"missing raw times for {row['manager']} / {row['files']}")
        rows[(row["manager"], row["files"])] = row
    return payload, rows


def count_label(count, es):
    if es:
        return f"{count} archivo" + ("s" if count != 1 else "")
    return f"{count} file" + ("s" if count != 1 else "")


def desktop(lang):
    payload, rows = load()
    es = lang == "es"
    width, height = 900, 530
    left, right, top = 190, 40, 102
    plot_w = width - left - right
    max_value = nice_max(max(max(row["times"]) for row in rows.values()))
    title = "Varianza real del benchmark" if es else "Real benchmark variance"
    subtitle = (
        "Cada punto es un commit medido; la marca vertical es la mediana"
        if es
        else "Each dot is one measured commit; the vertical mark is the median"
    )
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(24, 34, title, 20, "#172033", "700"),
        text(24, 56, subtitle, 12.5),
    ]
    plot_bottom = height - 64
    for tick in range(5):
        value = max_value * tick / 4
        x = left + (value / max_value) * plot_w
        parts.append(f'<line x1="{x:.1f}" y1="{top-16}" x2="{x:.1f}" y2="{plot_bottom}" stroke="#e6ebf2"/>')
        parts.append(text(x, height - 42, fmt(value), 10.5, "#667085", anchor="middle"))
    y = top
    row_h = 21
    group_gap = 20
    offsets = [-6, -4, -2, 0, 2, 4, 6]
    for count in COUNTS:
        parts.append(text(24, y + 3, count_label(count, es), 12.5, "#24314a", "700"))
        for manager in MANAGERS:
            row = rows[(manager, count)]
            center_y = y + 5
            parts.append(text(24, center_y + 12, META[manager][lang], 10.3, "#44536a"))
            for index, value in enumerate(sorted(row["times"])):
                x = left + (value / max_value) * plot_w
                dot_y = center_y + offsets[index % len(offsets)]
                parts.append(f'<circle cx="{x:.1f}" cy="{dot_y:.1f}" r="3.1" fill="{META[manager]["color"]}" opacity="0.58"/>')
            median_x = left + (row["medianSeconds"] / max_value) * plot_w
            parts.append(f'<line x1="{median_x:.1f}" y1="{center_y-8}" x2="{median_x:.1f}" y2="{center_y+10}" stroke="#101828" stroke-width="2"/>')
            parts.append(text(width - 34, center_y + 9, fmt(row["medianSeconds"]), 9.8, "#24314a", "650", "end"))
            y += row_h
        y += group_gap
    parts.append(text(width - right, height - 20, "segundos" if es else "seconds", 10.5, "#667085", anchor="end"))
    footer = f"n={payload['methodology']['runs']} por celda · medido {payload['methodology']['measuredAt']}" if es else f"n={payload['methodology']['runs']} per cell · measured {payload['methodology']['measuredAt']}"
    parts.append(text(24, height - 20, footer, 10.5, "#667085"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def mobile(lang):
    payload, rows = load()
    es = lang == "es"
    width, height = 390, 650
    left, right, top = 118, 42, 84
    plot_w = width - left - right
    max_value = nice_max(max(max(row["times"]) for row in rows.values()))
    title = "Varianza real" if es else "Real variance"
    subtitle = "un punto por commit" if es else "one dot per commit"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(18, 31, title, 18, "#172033", "700"),
        text(18, 52, subtitle, 11.5),
    ]
    y = top
    row_h = 20
    offsets = [-5, -3, -1, 1, 3, 5, 0]
    for count in COUNTS:
        parts.append(text(18, y + 2, count_label(count, es), 12, "#24314a", "700"))
        y += 13
        for manager in MANAGERS:
            row = rows[(manager, count)]
            center_y = y + 6
            short = META[manager][lang].replace("simple-git-hooks", "simple-git").replace("pre-commit local", "pre-commit")
            parts.append(text(18, center_y + 8, short, 8.8, "#44536a"))
            for index, value in enumerate(sorted(row["times"])):
                x = left + (value / max_value) * plot_w
                dot_y = center_y + offsets[index % len(offsets)]
                parts.append(f'<circle cx="{x:.1f}" cy="{dot_y:.1f}" r="2.4" fill="{META[manager]["color"]}" opacity="0.58"/>')
            median_x = left + (row["medianSeconds"] / max_value) * plot_w
            parts.append(f'<line x1="{median_x:.1f}" y1="{center_y-7}" x2="{median_x:.1f}" y2="{center_y+8}" stroke="#101828" stroke-width="1.8"/>')
            y += row_h
        y += 14
    scale_y = height - 54
    for tick in range(5):
        value = max_value * tick / 4
        x = left + (value / max_value) * plot_w
        parts.append(f'<line x1="{x:.1f}" y1="{scale_y-6}" x2="{x:.1f}" y2="{scale_y+6}" stroke="#d0d5dd"/>')
        parts.append(text(x, scale_y + 20, fmt(value), 9, "#667085", anchor="middle"))
    footer = f"n={payload['methodology']['runs']} · " + ("segundos" if es else "seconds")
    parts.append(text(18, height - 16, footer, 9.8, "#667085"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    outputs = {
        "hook-manager-benchmark-distribution-en.svg": desktop("en"),
        "hook-manager-benchmark-distribution-es.svg": desktop("es"),
        "hook-manager-benchmark-distribution-en-mobile.svg": mobile("en"),
        "hook-manager-benchmark-distribution-es-mobile.svg": mobile("es"),
    }
    for name, content in outputs.items():
        (RESULTS / name).write_text(content, encoding="utf-8")
    print("distribution-charts=" + ",".join(outputs))


if __name__ == "__main__":
    main()
