import json
import math
from html import escape
from pathlib import Path

from lab_common import RESULTS

MANAGERS = ["no-hook", "simple-git-hooks", "lefthook", "husky-lint-staged", "pre-commit-framework"]
META = {
    "no-hook": {"color": "#98a2b3", "en": "no hook", "es": "sin hook"},
    "husky-lint-staged": {"color": "#175cd3", "en": "husky + lint-staged", "es": "husky + lint-staged"},
    "simple-git-hooks": {"color": "#16803c", "en": "simple-git-hooks", "es": "simple-git-hooks"},
    "lefthook": {"color": "#6941c6", "en": "lefthook serial", "es": "lefthook en serie"},
    "pre-commit-framework": {"color": "#b54708", "en": "pre-commit local", "es": "pre-commit local"},
}


def fmt(value):
    if value >= 10:
        return f"{value:.1f}"
    return f"{value:.2f}"


def nice_max(value):
    if value <= 5:
        return math.ceil(value)
    if value <= 12:
        return math.ceil(value / 2) * 2
    return math.ceil(value / 5) * 5


def text(x, y, body, size=12, fill="#44536a", weight=None, anchor=None):
    attrs = [f'x="{x}"', f'y="{y}"', 'font-family="Inter,Arial,sans-serif"', f'font-size="{size}"', f'fill="{fill}"']
    if weight:
        attrs.append(f'font-weight="{weight}"')
    if anchor:
        attrs.append(f'text-anchor="{anchor}"')
    return f"<text {' '.join(attrs)}>{escape(body)}</text>"


def load():
    payload = json.loads((RESULTS / "benchmark.json").read_text(encoding="utf-8"))
    rows = {}
    for row in payload["rows"]:
        rows[(row["manager"], row["files"])] = row
    return payload, rows


def desktop(lang):
    payload, rows = load()
    es = lang == "es"
    width, height = 900, 430
    left, right, top, bottom = 72, 28, 104, 62
    plot_w = width - left - right
    plot_h = height - top - bottom
    counts = [1, 5, 50]
    max_value = nice_max(max(row["medianSeconds"] for row in rows.values()))
    title = "Tiempo total del commit por gestor" if es else "Total commit time by hook manager"
    subtitle = (
        f"Mediana de commits en caliente · eslint + prettier · medido {payload['methodology']['measuredAt']}"
        if es
        else f"Median warm commit · eslint + prettier · measured {payload['methodology']['measuredAt']}"
    )
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(24, 34, title, 20, "#172033", "700"),
        text(24, 56, subtitle, 12.5),
    ]
    legend_x = 405 if es else 430
    for index, manager in enumerate(MANAGERS):
        x = legend_x + (index % 2) * 220
        y = 22 + (index // 2) * 19
        parts.append(f'<rect x="{x}" y="{y - 9}" width="10" height="10" rx="2" fill="{META[manager]["color"]}"/>')
        parts.append(text(x + 15, y, META[manager][lang], 11.5))
    for tick in range(5):
        value = max_value * tick / 4
        y = top + plot_h - (value / max_value) * plot_h
        parts.append(f'<line x1="{left}" y1="{y:.1f}" x2="{width-right}" y2="{y:.1f}" stroke="#e6ebf2" stroke-width="1"/>')
        parts.append(text(left - 10, y + 4, fmt(value), 11, "#667085", anchor="end"))
    seconds = "segundos" if es else "seconds"
    parts.append(text(24, top + 12, seconds, 11, "#667085"))
    group_w = plot_w / len(counts)
    bar_w = 38
    for group_index, count in enumerate(counts):
        center = left + group_w * (group_index + 0.5)
        start = center - (len(MANAGERS) * bar_w + (len(MANAGERS) - 1) * 8) / 2
        for manager_index, manager in enumerate(MANAGERS):
            value = rows[(manager, count)]["medianSeconds"]
            x = start + manager_index * (bar_w + 8)
            bar_h = (value / max_value) * plot_h
            y = top + plot_h - bar_h
            parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w}" height="{bar_h:.1f}" rx="5" fill="{META[manager]["color"]}" opacity="0.92"/>')
            parts.append(text(x + bar_w / 2, y - 7, fmt(value), 11.5, "#24314a", "650", "middle"))
        label = f"{count} archivo" + ("s" if count != 1 else "") if es else f"{count} file" + ("s" if count != 1 else "")
        parts.append(text(center, height - 30, label, 12.5, "#24314a", "650", "middle"))
    footer = (
        f"n={payload['methodology']['runs']} corridas tras {payload['methodology']['warmups']} calentamientos · Windows 11 · Node {payload['versions']['node']}"
        if es
        else f"n={payload['methodology']['runs']} runs after {payload['methodology']['warmups']} warmups · Windows 11 · Node {payload['versions']['node']}"
    )
    parts.append(text(width - 24, height - 12, footer, 10.5, "#667085", anchor="end"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def mobile(lang):
    payload, rows = load()
    es = lang == "es"
    width, height = 390, 690
    counts = [1, 5, 50]
    max_value = nice_max(max(row["medianSeconds"] for row in rows.values()))
    title = "Tiempo real del commit" if es else "Real commit time"
    subtitle = f"Mediana · medido {payload['methodology']['measuredAt']}" if es else f"Median · measured {payload['methodology']['measuredAt']}"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(18, 32, title, 19, "#172033", "700"),
        text(18, 54, subtitle, 12),
    ]
    y = 92
    label_w = 142
    bar_max = width - label_w - 62
    for count in counts:
        heading = f"{count} archivo" + ("s" if count != 1 else "") if es else f"{count} file" + ("s" if count != 1 else "")
        parts.append(text(18, y, heading, 13, "#24314a", "700"))
        y += 18
        for manager in MANAGERS:
            value = rows[(manager, count)]["medianSeconds"]
            bar_w = max(2, (value / max_value) * bar_max)
            parts.append(text(18, y + 12, META[manager][lang], 10.5, "#44536a"))
            parts.append(f'<rect x="{label_w}" y="{y}" width="{bar_w:.1f}" height="15" rx="4" fill="{META[manager]["color"]}" opacity="0.92"/>')
            parts.append(text(label_w + bar_w + 7, y + 12, fmt(value), 10.5, "#24314a", "650"))
            y += 28
        y += 18
    scale_y = height - 55
    parts.append(text(18, scale_y, f"0–{fmt(max_value)} " + ("segundos" if es else "seconds"), 10.5, "#667085"))
    footer = f"n={payload['methodology']['runs']} · eslint + prettier · Windows 11"
    parts.append(text(18, height - 24, footer, 10.5, "#667085"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main():
    outputs = {
        "hook-manager-benchmark-en.svg": desktop("en"),
        "hook-manager-benchmark-es.svg": desktop("es"),
        "hook-manager-benchmark-en-mobile.svg": mobile("en"),
        "hook-manager-benchmark-es-mobile.svg": mobile("es"),
    }
    for name, content in outputs.items():
        (RESULTS / name).write_text(content, encoding="utf-8")
    print("charts=" + ",".join(outputs))


if __name__ == "__main__":
    main()
