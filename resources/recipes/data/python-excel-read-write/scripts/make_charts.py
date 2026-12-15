"""Generate the benchmark evidence SVG from measured results."""

import argparse
import json
import math
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"
INK = "#1c2530"
MUTED = "#5c6b7a"
GRID = "#dbe3ea"

READ_OPS = [
    "pandas-openpyxl-read",
    "pandas-calamine-read",
    "openpyxl-readonly-read",
    "openpyxl-normal-read",
]
WRITE_OPS = [
    "pandas-openpyxl-write",
    "openpyxl-normal-write",
    "openpyxl-writeonly-write",
    "xlsxwriter-write",
    "xlsxwriter-constant-memory-write",
]
COLORS = {
    "pandas-openpyxl-read": "#1e62b3",
    "pandas-calamine-read": "#0e7a4f",
    "openpyxl-readonly-read": "#6a4ca3",
    "openpyxl-normal-read": "#c43d3d",
    "pandas-openpyxl-write": "#b3451e",
    "openpyxl-normal-write": "#a01e64",
    "openpyxl-writeonly-write": "#1e88a8",
    "xlsxwriter-write": "#7a6410",
    "xlsxwriter-constant-memory-write": "#d97706",
}
DASHED = {"openpyxl-writeonly-write", "xlsxwriter-constant-memory-write"}

T = {
    "en": {
        "title": "Excel workbook operations scale very differently",
        "subtitle": "Median of 3 fresh subprocess runs, same generated rows. Lines connect 10K and 100K rows; labels show the 100K value.",
        "read_memory": "Read: peak memory",
        "write_memory": "Write: peak memory",
        "read_time": "Read: elapsed time",
        "write_time": "Write: elapsed time",
        "source": "Source: results/benchmark-results.json · measured {date} · Python 3.15.2, pandas 3.1.2, openpyxl 3.1.5",
        "labels": {
            "pandas-openpyxl-read": "pandas/openpyxl",
            "pandas-calamine-read": "pandas/calamine",
            "openpyxl-readonly-read": "openpyxl read_only",
            "openpyxl-normal-read": "openpyxl normal",
            "pandas-openpyxl-write": "pandas/openpyxl",
            "openpyxl-normal-write": "openpyxl normal",
            "openpyxl-writeonly-write": "openpyxl write_only",
            "xlsxwriter-write": "xlsxwriter",
            "xlsxwriter-constant-memory-write": "xlsxwriter constant",
        },
    },
    "es": {
        "title": "Las operaciones con workbooks Excel escalan de formas muy distintas",
        "subtitle": "Mediana de 3 corridas en subprocesos nuevos, mismas filas generadas. Las líneas conectan 10K y 100K filas; las etiquetas muestran el valor de 100K.",
        "read_memory": "Lectura: memoria pico",
        "write_memory": "Escritura: memoria pico",
        "read_time": "Lectura: tiempo transcurrido",
        "write_time": "Escritura: tiempo transcurrido",
        "source": "Fuente: results/benchmark-results.json · medido el {date} · Python 3.15.2, pandas 3.1.2, openpyxl 3.1.5",
        "labels": {
            "pandas-openpyxl-read": "pandas/openpyxl",
            "pandas-calamine-read": "pandas/calamine",
            "openpyxl-readonly-read": "openpyxl read_only",
            "openpyxl-normal-read": "openpyxl normal",
            "pandas-openpyxl-write": "pandas/openpyxl",
            "openpyxl-normal-write": "openpyxl normal",
            "openpyxl-writeonly-write": "openpyxl write_only",
            "xlsxwriter-write": "xlsxwriter",
            "xlsxwriter-constant-memory-write": "xlsxwriter constant",
        },
    },
}


def esc(value) -> str:
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(parts, x, y, content, size=12, fill=INK, anchor="start", weight=None):
    weight_attr = f' font-weight="{weight}"' if weight else ""
    parts.append(
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
        f'font-family="{FONT}"{weight_attr}>{esc(content)}</text>'
    )


def svg_open(width: int, height: int) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-family="{FONT}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]


def fmt_memory(mb: float) -> str:
    return f"{mb / 1000:.1f} GB" if mb >= 1000 else f"{mb:.0f} MB"


def fmt_time(seconds: float) -> str:
    return f"{seconds:.2f}s" if seconds < 1 else f"{seconds:.1f}s"


def log_ticks(min_value: float, max_value: float, memory: bool) -> list[float]:
    candidates = [50, 100, 200, 500, 1000, 2000] if memory else [0.05, 0.1, 0.2, 0.5, 1, 2, 5, 10]
    return [value for value in candidates if min_value <= value <= max_value]


def build_chart(data: dict, lang: str, mobile: bool) -> str:
    labels = T[lang]
    summary = {
        (item["operation"], item["rows"]): item
        for item in data.get("summary", [])
    }
    sizes = sorted({rows for _, rows in summary})[:2]
    if len(sizes) < 2:
        raise ValueError("benchmark summary needs two row sizes")
    date = data.get("measured_at", "")[:10]

    if mobile:
        width, height = 360, 986
        panel_positions = {
            "read_memory": (18, 118),
            "write_memory": (18, 338),
            "read_time": (18, 558),
            "write_time": (18, 778),
        }
        panel_w, panel_h = 342, 180
        title_size, subtitle_size = 15, 9.5
        panel_title_size = 11.5
        tick_size, axis_size, endpoint_size, source_size = 9.2, 9.5, 10.5, 9
        endpoint_gap = 14
    else:
        width, height = 1180, 790
        panel_positions = {
            "read_memory": (54, 108),
            "write_memory": (624, 108),
            "read_time": (54, 414),
            "write_time": (624, 414),
        }
        panel_w, panel_h = 500, 250
        title_size, subtitle_size = 22, 13
        panel_title_size = 14
        tick_size, axis_size, endpoint_size, source_size = 10, 10.5, 10.8, 10.5
        endpoint_gap = 15

    parts = svg_open(width, height)
    if mobile:
        title_lines = textwrap.wrap(labels["title"], width=46)
        for line_index, line in enumerate(title_lines):
            text(parts, 20, 30 + line_index * 19, line, size=title_size, weight="600")
        subtitle_lines = textwrap.wrap(labels["subtitle"], width=64)
        subtitle_top = 30 + (len(title_lines) - 1) * 19 + 18
        for line_index, line in enumerate(subtitle_lines):
            text(parts, 20, subtitle_top + line_index * 13, line, size=subtitle_size, fill=MUTED)
    else:
        text(parts, 28, 38, labels["title"], size=title_size, weight="600")
        text(parts, 28, 60, labels["subtitle"], size=subtitle_size, fill=MUTED)

    def panel_metric(item: dict, metric: str) -> float:
        if metric == "memory":
            return item["median_peak_rss_bytes"] / 1e6
        return item["median_seconds"]

    def draw_panel(key: str, operations: list[str], metric: str) -> None:
        x0, y0 = panel_positions[key]
        title = labels[key]
        text(parts, x0, y0, title, size=panel_title_size, weight="600")

        points = {}
        values = []
        for operation in operations:
            pair = []
            for rows in sizes:
                item = summary.get((operation, rows))
                if item:
                    value = panel_metric(item, metric)
                    pair.append((rows, value))
                    values.append(value)
            if len(pair) == 2:
                points[operation] = pair
        if not points:
            return

        min_value = min(values) * 0.82
        max_value = max(values) * 1.18
        plot_x = x0 + (40 if mobile else 54)
        plot_y = y0 + 22
        plot_w = panel_w - (190 if mobile else 225)
        plot_h = panel_h - 62
        x_positions = [plot_x + 22, plot_x + plot_w - 22]

        def ymap(value: float) -> float:
            return plot_y + plot_h - (math.log10(value) - math.log10(min_value)) / (math.log10(max_value) - math.log10(min_value)) * plot_h

        ticks = log_ticks(min_value, max_value, metric == "memory")
        for tick in ticks:
            y = ymap(tick)
            parts.append(f'<line x1="{plot_x}" y1="{y:.1f}" x2="{plot_x + plot_w}" y2="{y:.1f}" stroke="{GRID}" stroke-width="0.8"/>')
            label = fmt_memory(tick) if metric == "memory" else fmt_time(tick)
            text(parts, plot_x - 7, y + 4, label, size=tick_size, fill=MUTED, anchor="end")
        parts.append(f'<rect x="{plot_x}" y="{plot_y}" width="{plot_w}" height="{plot_h}" fill="none" stroke="{GRID}"/>')
        for x, rows in zip(x_positions, sizes):
            parts.append(f'<line x1="{x}" y1="{plot_y}" x2="{x}" y2="{plot_y + plot_h}" stroke="{GRID}" stroke-width="0.5"/>')
            row_label = f"{rows // 1000}K"
            text(parts, x, plot_y + plot_h + 18, row_label, size=axis_size, fill=MUTED, anchor="middle")

        endpoint_labels = []
        for operation, pair in points.items():
            color = COLORS[operation]
            coords = [(x_positions[i], ymap(value)) for i, (_, value) in enumerate(pair)]
            dash = ' stroke-dasharray="5 4"' if operation in DASHED else ""
            parts.append(
                f'<path d="M{coords[0][0]:.1f},{coords[0][1]:.1f} L{coords[1][0]:.1f},{coords[1][1]:.1f}" '
                f'fill="none" stroke="{color}" stroke-width="2.3"{dash}/>'
            )
            for x, y in coords:
                parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="3.6" fill="{color}"/>')
            final_value = pair[-1][1]
            value_label = fmt_memory(final_value) if metric == "memory" else fmt_time(final_value)
            endpoint_labels.append([coords[1][1], operation, f"{labels['labels'][operation]} · {value_label}", color])

        endpoint_labels.sort()
        min_gap = endpoint_gap
        for index in range(1, len(endpoint_labels)):
            if endpoint_labels[index][0] - endpoint_labels[index - 1][0] < min_gap:
                endpoint_labels[index][0] = endpoint_labels[index - 1][0] + min_gap
        max_label_y = plot_y + plot_h - 2
        overflow = endpoint_labels[-1][0] - max_label_y if endpoint_labels else 0
        if overflow > 0:
            for label in endpoint_labels:
                label[0] -= overflow
        for y, _, label, color in endpoint_labels:
            text(parts, plot_x + plot_w + 8, y + 4, label, size=endpoint_size, fill=color)

    draw_panel("read_memory", READ_OPS, "memory")
    draw_panel("write_memory", WRITE_OPS, "memory")
    draw_panel("read_time", READ_OPS, "time")
    draw_panel("write_time", WRITE_OPS, "time")

    if mobile:
        source_lines = textwrap.wrap(labels["source"].format(date=date), width=76)
        for line_index, line in enumerate(source_lines):
            text(parts, 20, height - 14 - (len(source_lines) - 1 - line_index) * 12, line, size=source_size, fill=MUTED)
    else:
        text(parts, 28, height - 14, labels["source"].format(date=date), size=source_size, fill=MUTED)
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(ROOT / "results" / "benchmark-results.json"))
    parser.add_argument("--output-dir", default=str(ROOT / "results"))
    args = parser.parse_args()

    source = Path(args.input)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    data = json.loads(source.read_text(encoding="utf-8"))

    outputs = {
        "excel-engine-benchmark.svg": build_chart(data, "en", mobile=False),
        "excel-engine-benchmark-mobile.svg": build_chart(data, "en", mobile=True),
        "excel-engine-benchmark.es.svg": build_chart(data, "es", mobile=False),
        "excel-engine-benchmark-mobile.es.svg": build_chart(data, "es", mobile=True),
    }
    for name, content in outputs.items():
        (output_dir / name).write_text(content, encoding="utf-8")
        print(f"wrote {output_dir / name}")


if __name__ == "__main__":
    main()
