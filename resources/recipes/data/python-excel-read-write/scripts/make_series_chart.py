"""Generate the RSS-over-time evidence SVG from the measured write series."""

import argparse
import json
import textwrap
from pathlib import Path

from make_charts import COLORS, FONT, GRID, INK, MUTED, esc, svg_open, text

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"

ORDER = [
    "openpyxl-normal-write",
    "xlsxwriter-write",
    "openpyxl-writeonly-write",
    "xlsxwriter-constant-memory-write",
]
DASHED = {"openpyxl-writeonly-write", "xlsxwriter-constant-memory-write"}

T = {
    "en": {
        "title": "Streaming writers stay flat while rows are written",
        "subtitle": "Resident memory of one measured 100K-row run per operation, sampled externally every 5 ms from process spawn to exit.",
        "axis_y": "process memory (MB)",
        "axis_x": "seconds since process start",
        "source": "Source: results/benchmark-series.json · measured {date} · single runs, they document shape, not rankings",
        "labels": {
            "openpyxl-normal-write": "openpyxl normal · peaks at {peak} MB",
            "xlsxwriter-write": "xlsxwriter default · peaks at {peak} MB",
            "openpyxl-writeonly-write": "openpyxl write_only · flat at {peak} MB",
            "xlsxwriter-constant-memory-write": "xlsxwriter constant_memory · flat at {peak} MB",
        },
    },
    "es": {
        "title": "Los escritores streaming se mantienen planos mientras se escriben las filas",
        "subtitle": "Memoria residente de una corrida medida de 100K filas por operación, muestreada externamente cada 5 ms desde el arranque hasta la salida del proceso.",
        "axis_y": "memoria del proceso (MB)",
        "axis_x": "segundos desde el inicio del proceso",
        "source": "Fuente: results/benchmark-series.json · medido el {date} · corridas únicas: documentan forma, no rankings",
        "labels": {
            "openpyxl-normal-write": "openpyxl normal · pico de {peak} MB",
            "xlsxwriter-write": "xlsxwriter default · pico de {peak} MB",
            "openpyxl-writeonly-write": "openpyxl write_only · plano en {peak} MB",
            "xlsxwriter-constant-memory-write": "xlsxwriter constant_memory · plano en {peak} MB",
        },
    },
}


def downsample(samples: list[list[float]], target: int = 240) -> list[list[float]]:
    if len(samples) <= target:
        return samples
    step = len(samples) / target
    picked = [samples[int(i * step)] for i in range(target)]
    if picked[-1] is not samples[-1]:
        picked.append(samples[-1])
    return picked


def build_series_chart(data: dict, lang: str, mobile: bool) -> str:
    labels = T[lang]
    series = {item["operation"]: item for item in data["series"]}
    date = data.get("measured_at", "")[:10]

    max_time = max(
        sample[0] for item in series.values() for sample in item["samples"]
    )
    max_mb = max(
        sample[1] / 1e6 for item in series.values() for sample in item["samples"]
    )
    x_max = int(max_time) + 1
    y_max = int((max_mb + 99) // 100) * 100

    if mobile:
        width, height = 360, 580
        plot_x, plot_y = 48, 132
        plot_w, plot_h = 290, 240
        title_size, subtitle_size, tick_size, legend_size, source_size = 15, 10.5, 11, 11.5, 9.5
        legend_top = plot_y + plot_h + 56
    else:
        width, height = 900, 540
        plot_x, plot_y = 64, 96
        plot_w, plot_h = 800, 260
        title_size, subtitle_size, tick_size, legend_size, source_size = 20, 12, 11.5, 12, 11
        legend_top = plot_y + plot_h + 66

    parts = svg_open(width, height)

    if mobile:
        title_lines = textwrap.wrap(labels["title"], width=44)
        for index, line in enumerate(title_lines):
            text(parts, 20, 30 + index * 19, line, size=title_size, weight="600")
        subtitle_lines = textwrap.wrap(labels["subtitle"], width=62)
        subtitle_top = 30 + (len(title_lines) - 1) * 19 + 18
        for index, line in enumerate(subtitle_lines):
            text(parts, 20, subtitle_top + index * 13, line, size=subtitle_size, fill=MUTED)
    else:
        text(parts, 28, 38, labels["title"], size=title_size, weight="600")
        subtitle_lines = textwrap.wrap(labels["subtitle"], width=128)
        for index, line in enumerate(subtitle_lines):
            text(parts, 28, 60 + index * 15, line, size=subtitle_size, fill=MUTED)

    def xmap(seconds: float) -> float:
        return plot_x + (seconds / x_max) * plot_w

    def ymap(mb: float) -> float:
        return plot_y + plot_h - (mb / y_max) * plot_h

    for mb in range(0, y_max + 1, 100):
        y = ymap(mb)
        parts.append(
            f'<line x1="{plot_x}" y1="{y:.1f}" x2="{plot_x + plot_w}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1"/>'
        )
        text(parts, plot_x - 8, y + 4, str(mb), size=tick_size, fill=MUTED, anchor="end")
    for seconds in range(0, x_max + 1):
        x = xmap(seconds)
        parts.append(
            f'<line x1="{x:.1f}" y1="{plot_y}" x2="{x:.1f}" y2="{plot_y + plot_h}" stroke="{GRID}" stroke-width="1"/>'
        )
        text(parts, x, plot_y + plot_h + 18, f"{seconds}s", size=tick_size, fill=MUTED, anchor="middle")

    text(parts, plot_x - 40 if mobile else plot_x - 46, plot_y - 10, labels["axis_y"], size=tick_size, fill=MUTED)
    if not mobile:
        text(parts, plot_x + plot_w, plot_y + plot_h + 38, labels["axis_x"], size=tick_size, fill=MUTED, anchor="end")

    legend_entries = []
    for operation in ORDER:
        item = series.get(operation)
        if not item:
            continue
        samples = downsample(item["samples"])
        points = " ".join(f"{xmap(s[0]):.1f},{ymap(s[1] / 1e6):.1f}" for s in samples)
        color = COLORS[operation]
        dash = ' stroke-dasharray="7 4"' if operation in DASHED else ""
        parts.append(
            f'<polyline points="{points}" fill="none" stroke="{color}" stroke-width="2.4"{dash} stroke-linejoin="round" stroke-linecap="round"/>'
        )
        peak_mb = round(max(s[1] for s in item["samples"]) / 1e6)
        legend_entries.append((operation, color, labels["labels"][operation].format(peak=peak_mb)))

    x_cursor = 24 if mobile else 64
    y_cursor = legend_top
    for operation, color, label in legend_entries:
        dash = ' stroke-dasharray="7 4"' if operation in DASHED else ""
        parts.append(
            f'<line x1="{x_cursor}" y1="{y_cursor - 4}" x2="{x_cursor + 26}" y2="{y_cursor - 4}" stroke="{color}" stroke-width="2.6"{dash}/>'
        )
        if mobile:
            wrapped = textwrap.wrap(label, width=52)
        else:
            wrapped = textwrap.wrap(label, width=96)
        for index, line in enumerate(wrapped):
            text(parts, x_cursor + 34, y_cursor + index * 13, line, size=legend_size)
        y_cursor += 19 + (len(wrapped) - 1) * 13

    source_text = labels["source"].format(date=date)
    if mobile:
        source_lines = textwrap.wrap(source_text, width=64)
    else:
        source_lines = [source_text]
    source_y = height - 16 - (len(source_lines) - 1) * 12
    for index, line in enumerate(source_lines):
        text(parts, 24 if mobile else 28, source_y + index * 12, line, size=source_size, fill=MUTED)

    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(RESULTS / "benchmark-series.json"))
    parser.add_argument("--output-dir", default=str(RESULTS))
    args = parser.parse_args()

    data = json.loads(Path(args.input).read_text(encoding="utf-8"))
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    for lang in ("en", "es"):
        suffix = "" if lang == "en" else ".es"
        for mobile in (False, True):
            variant = "-mobile" if mobile else ""
            name = f"excel-write-memory-timeline{variant}{suffix}.svg"
            chart = build_series_chart(data, lang, mobile)
            (output_dir / name).write_text(chart, encoding="utf-8")
            print(f"wrote {output_dir / name}")


if __name__ == "__main__":
    main()
