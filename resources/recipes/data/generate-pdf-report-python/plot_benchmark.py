"""Generate benchmark distribution SVGs (desktop/mobile, EN/ES) from hyperfine-raw.json."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RAW_PATH = ROOT / "output" / "hyperfine-raw.json"

FPDF2_COLOR = "#d97706"
REPORTLAB_COLOR = "#1f6feb"
TEXT_COLOR = "#0f172a"
MUTED_COLOR = "#475569"
GRID_COLOR = "#e2e8f0"
BG_COLOR = "#f8fafc"

X_MIN, X_MAX = 0.9, 3.15

STRINGS = {
    "en": {
        "title": "ReportLab is faster — and more consistent",
        "subtitle": "Wall-clock seconds per end-to-end process, 10 runs per command. Dots are individual runs; ticks are medians.",
        "subtitle_m1": "Wall-clock seconds per end-to-end process,",
        "subtitle_m2": "10 runs per command. Dots: runs; ticks: medians.",
        "source_m1": "hyperfine 2.0.0 · end-to-end CLI time · Python 3.13.17 on Windows 11",
        "source_m2": "measured 2026-12-14 · data: output/hyperfine-raw.json",
        "group_single": "One multipage report",
        "group_batch": "100 one-page invoices",
        "source": "hyperfine 2.0.0 · end-to-end CLI time · Python 3.13.17 on Windows 11 · measured 2026-12-14 · data: output/hyperfine-raw.json",
        "seconds": "seconds",
    },
    "es": {
        "title": "ReportLab es más rápido — y más estable",
        "subtitle": "Segundos de reloj por proceso completo, 10 ejecuciones por comando. Puntos: ejecuciones; marcas: medianas.",
        "subtitle_m1": "Segundos de reloj por proceso completo,",
        "subtitle_m2": "10 ejecuciones por comando. Puntos: ejecuciones; marcas: medianas.",
        "source_m1": "hyperfine 2.0.0 · tiempo CLI completo · Python 3.13.17 en Windows 11",
        "source_m2": "medido 2026-12-14 · datos: output/hyperfine-raw.json",
        "group_single": "Un reporte multipágina",
        "group_batch": "100 facturas de una página",
        "source": "hyperfine 2.0.0 · tiempo CLI completo · Python 3.13.17 en Windows 11 · medido 2026-12-14 · datos: output/hyperfine-raw.json",
        "seconds": "segundos",
    },
}


def load_series() -> dict[str, list[float]]:
    raw = json.loads(RAW_PATH.read_text(encoding="utf-8"))
    series = {}
    for result in raw["results"]:
        times = [m["time_wall_clock"]["value"] for m in result["measurements"]]
        series[result["name"]] = sorted(times)
    return series


def median(values: list[float]) -> float:
    mid = len(values) // 2
    return (values[mid - 1] + values[mid]) / 2 if len(values) % 2 == 0 else values[mid]


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def build_svg(series: dict[str, list[float]], lang: str, mobile: bool) -> str:
    t = STRINGS[lang]
    if mobile:
        width, height = 600, 720
        plot_left, plot_right = 128, 570
        title_size, sub_size, group_size, label_size, tick_size, note_size = 21, 13, 16, 14, 13, 11.5
        group_ys = [("single", 205, 265), ("batch", 440, 500)]
        group_label_ys = {"single": 160, "batch": 395}
        axis_y = 585
        note_y = 665
        dot_r = 5
    else:
        width, height = 1100, 560
        plot_left, plot_right = 270, 1060
        title_size, sub_size, group_size, label_size, tick_size, note_size = 25, 14.5, 17, 14.5, 13, 12
        group_ys = [("single", 165, 215), ("batch", 345, 395)]
        group_label_ys = {"single": 125, "batch": 305}
        axis_y = 455
        note_y = 530
        dot_r = 6.5

    def sx(value: float) -> float:
        return plot_left + (value - X_MIN) / (X_MAX - X_MIN) * (plot_right - plot_left)

    rows = [
        ("single", "fpdf2", "single report - fpdf2", FPDF2_COLOR, group_ys[0][1]),
        ("single", "reportlab", "single report - reportlab", REPORTLAB_COLOR, group_ys[0][2]),
        ("batch", "fpdf2", "100 invoices - fpdf2", FPDF2_COLOR, group_ys[1][1]),
        ("batch", "reportlab", "100 invoices - reportlab", REPORTLAB_COLOR, group_ys[1][2]),
    ]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(t["title"])}</title><desc id="desc">{esc(t["subtitle"])}</desc>',
        f'<rect width="100%" height="100%" rx="18" fill="{BG_COLOR}"/>',
        f'<text x="42" y="{52 if not mobile else 46}" font-family="Inter,Arial,sans-serif" font-size="{title_size}" font-weight="700" fill="{TEXT_COLOR}">{esc(t["title"])}</text>',
        *([f'<text x="42" y="{80 if not mobile else 74}" font-family="Inter,Arial,sans-serif" font-size="{sub_size}" fill="{MUTED_COLOR}">{esc(t["subtitle"])}</text>'] if not mobile else [
            f'<text x="42" y="76" font-family="Inter,Arial,sans-serif" font-size="{sub_size}" fill="{MUTED_COLOR}">{esc(t["subtitle_m1"])}</text>',
            f'<text x="42" y="96" font-family="Inter,Arial,sans-serif" font-size="{sub_size}" fill="{MUTED_COLOR}">{esc(t["subtitle_m2"])}</text>',
        ]),
    ]

    # x grid + ticks
    xticks = [1.0, 1.5, 2.0, 2.5, 3.0] if not mobile else [1.0, 2.0, 3.0]
    plot_top = min(g[1] for g in group_ys) - 30
    plot_bottom = axis_y - 24
    for xv in xticks:
        x = sx(xv)
        parts.append(f'<line x1="{x:.1f}" y1="{plot_top}" x2="{x:.1f}" y2="{plot_bottom}" stroke="{GRID_COLOR}" stroke-width="1"/>')
        parts.append(f'<text x="{x:.1f}" y="{axis_y}" font-family="Inter,Arial,sans-serif" font-size="{tick_size}" fill="{MUTED_COLOR}" text-anchor="middle">{xv:.1f} s</text>')

    # group labels
    for key, ylabel in group_label_ys.items():
        text = t["group_single"] if key == "single" else t["group_batch"]
        parts.append(f'<text x="42" y="{ylabel}" font-family="Inter,Arial,sans-serif" font-size="{group_size}" font-weight="700" fill="{TEXT_COLOR}">{esc(text)}</text>')

    jitter = [-9, 7, -4, 10, -11, 3, -7, 11, -2, 6]
    for _group, engine, key, color, y in rows:
        values = series[key]
        med = median(values)
        parts.append(f'<text x="{plot_left - 14}" y="{y + 5}" font-family="Inter,Arial,sans-serif" font-size="{label_size}" font-weight="600" fill="{color}" text-anchor="end">{engine}</text>')
        parts.append(f'<line x1="{plot_left}" y1="{y}" x2="{plot_right}" y2="{y}" stroke="{GRID_COLOR}" stroke-width="1"/>')
        for i, value in enumerate(values):
            x = sx(value)
            dy = jitter[i % len(jitter)] * (0.8 if mobile else 1.0)
            parts.append(f'<circle cx="{x:.1f}" cy="{y + dy:.1f}" r="{dot_r}" fill="{color}" fill-opacity="0.5"/>')
        xmed = sx(med)
        parts.append(f'<line x1="{xmed:.1f}" y1="{y - 13}" x2="{xmed:.1f}" y2="{y + 13}" stroke="{color}" stroke-width="4"/>')
        parts.append(f'<text x="{xmed:.1f}" y="{y - 20}" font-family="Inter,Arial,sans-serif" font-size="{tick_size}" font-weight="700" fill="{color}" text-anchor="middle">{med:.3f} s</text>')

    if mobile:
        parts.append(f'<text x="42" y="{note_y}" font-family="Inter,Arial,sans-serif" font-size="{note_size}" fill="{MUTED_COLOR}">{esc(t["source_m1"])}</text>')
        parts.append(f'<text x="42" y="{note_y + 20}" font-family="Inter,Arial,sans-serif" font-size="{note_size}" fill="{MUTED_COLOR}">{esc(t["source_m2"])}</text>')
    else:
        parts.append(f'<text x="42" y="{note_y}" font-family="Inter,Arial,sans-serif" font-size="{note_size}" fill="{MUTED_COLOR}">{esc(t["source"])}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    series = load_series()
    out_dir = ROOT / "output"
    for lang in ("en", "es"):
        for mobile in (False, True):
            suffix = "-mobile" if mobile else ""
            lang_suffix = ".es" if lang == "es" else ""
            path = out_dir / f"benchmark-distribution{suffix}{lang_suffix}.svg"
            path.write_text(build_svg(series, lang, mobile), encoding="utf-8")
            print(f"Created {path.name} {path.stat().st_size} bytes")


if __name__ == "__main__":
    main()
