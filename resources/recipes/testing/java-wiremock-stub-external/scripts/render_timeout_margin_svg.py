"""Render localized desktop and mobile SVGs from the measured timeout margin dataset."""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
SUMMARY_PATH = RESULTS / "timeout-margin-summary.json"
CSV_PATH = RESULTS / "timeout-margin.csv"

STRINGS = {
    "en": {
        "title": "Client timeout margin against a delayed stub",
        "title_mobile": "Client timeout margin against a delayed stub",
        "subtitle": "{runs} measured runs after {warmup} warmups · client timeout {timeout} ms · stub delay {delay} ms",
        "timeout_line": "client timeout {timeout} ms",
        "delay_line": "WireMock delayed response {delay} ms",
        "cluster": "measured timeouts: {min}–{max} ms",
        "mean": "mean {mean} ms",
        "margin": "margin ≈ {margin} ms",
        "axis": "elapsed time (ms)",
        "source": "Source: timeout-margin.csv · measured {date}",
        "aria": "Strip chart of 25 measured client timeouts clustered near 264 milliseconds, far below the 1200 millisecond delayed response line",
    },
    "es": {
        "title": "Margen del timeout del cliente frente a un stub demorado",
        "title_mobile": "Margen del timeout del cliente",
        "subtitle": "{runs} corridas medidas tras {warmup} de calentamiento · timeout de cliente {timeout} ms · delay del stub {delay} ms",
        "timeout_line": "timeout de cliente {timeout} ms",
        "delay_line": "respuesta demorada de WireMock {delay} ms",
        "cluster": "timeouts medidos: {min}–{max} ms",
        "mean": "media {mean} ms",
        "margin": "margen ≈ {margin} ms",
        "axis": "tiempo transcurrido (ms)",
        "source": "Fuente: timeout-margin.csv · medido el {date}",
        "aria": "Gráfico de dispersión de 25 timeouts de cliente medidos agrupados cerca de 264 milisegundos, muy por debajo de la línea de respuesta demorada de 1200 milisegundos",
    },
}

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d0d5dd"
DOT_FILL = "#175cd3"
TIMEOUT_GREEN = "#12b76a"
DELAY_RED = "#d92d20"
FONT = "Inter,Arial,sans-serif"
MONO = "Consolas,Menlo,monospace"


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def text(x: float, y: float, value: str, size: int, fill: str = INK, weight: int = 400, family: str = FONT, anchor: str = "start") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" '
        f'fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def line(x1: float, y1: float, x2: float, y2: float, stroke: str, width: float = 1, dash: str = "") -> str:
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{width}"{dash_attr}/>'


def circle(cx: float, cy: float, r: float, fill: str, opacity: float = 0.75) -> str:
    return f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" fill="{fill}" fill-opacity="{opacity}"/>'


def load() -> tuple[dict, list[float]]:
    summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    values: list[float] = []
    for row in CSV_PATH.read_text(encoding="utf-8").splitlines()[1:]:
        run, elapsed = row.split(",")
        if elapsed.strip():
            values.append(float(elapsed))
    if len(values) != summary["timeouts"]:
        raise RuntimeError("csv/summary mismatch: measured points differ from the summary")
    return summary, values


def fmt(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".") if value != int(value) else str(int(value))


def render(summary: dict, values: list[float], locale: str, mobile: bool) -> str:
    s = STRINGS[locale]
    width, height = (360, 430) if mobile else (720, 350)
    margin_x = 18 if mobile else 24
    plot_top = 128 if mobile else 108
    plot_bottom = height - (120 if mobile else 88)
    lane_mid = (plot_top + plot_bottom) / 2
    lane_half = 34 if mobile else 26

    scale_max = 1300.0
    x0 = margin_x + 8
    x1 = width - margin_x - 8

    def sx(ms: float) -> float:
        return x0 + (ms / scale_max) * (x1 - x0)

    out = [f'<rect width="{width}" height="{height}" fill="#ffffff"/>']
    out.append(text(margin_x, 30 if not mobile else 28, s["title_mobile"] if mobile else s["title"], 15 if mobile else 18, INK, 700))

    subtitle = s["subtitle"].format(runs=summary["measuredRuns"], warmup=summary["warmupRuns"], timeout=summary["clientTimeoutMs"], delay=summary["serverDelayMs"])
    if mobile:
        # split subtitle into two lines for narrow layout
        parts = subtitle.split(" · ")
        out.append(text(margin_x, 50, " · ".join(parts[:2]), 10, MUTED))
        out.append(text(margin_x, 66, " · ".join(parts[2:]), 10, MUTED))
    else:
        out.append(text(margin_x, 52, subtitle, 11, MUTED))

    # gridlines and axis ticks
    axis_y = plot_bottom + 14
    tick_size = 9 if mobile else 10
    for ms in range(0, 1301, 250):
        x = sx(ms)
        out.append(line(x, plot_top - 6, x, axis_y + 4, GRID, 0.8))
        label = str(ms)
        out.append(text(x, axis_y + 18, label, tick_size, MUTED, 400, MONO, "middle"))
    out.append(text((x0 + x1) / 2, axis_y + (34 if mobile else 32), s["axis"], 10, MUTED, 400, FONT, "middle"))

    # strip lane
    out.append(line(x0, lane_mid, x1, lane_mid, GRID, 1))

    # client timeout reference line (dashed green)
    tx = sx(summary["clientTimeoutMs"])
    out.append(line(tx, plot_top - 10, tx, plot_bottom + 6, TIMEOUT_GREEN, 1.6, "5,4"))
    # server delay reference line (solid red)
    dx = sx(summary["serverDelayMs"])
    out.append(line(dx, plot_top - 10, dx, plot_bottom + 6, DELAY_RED, 2))

    # data points with deterministic vertical jitter spread over the lane
    count = len(values)
    for index, value in enumerate(values):
        fraction = (index % 7) / 6.0  # 7 lanes, deterministic
        jitter = (fraction - 0.5) * 2 * lane_half
        out.append(circle(sx(value), lane_mid + jitter, 4 if mobile else 4.5, DOT_FILL))

    # annotations
    cluster_x = sx(summary["meanMs"])
    margin_ms = summary["serverDelayMs"] - summary["maxMs"]
    label_size = 10 if mobile else 11
    if mobile:
        out.append(text(tx + 8, plot_top - 30, s["timeout_line"].format(timeout=summary["clientTimeoutMs"]), 10, "#067647", 700))
        out.append(text(cluster_x + 14, lane_mid - lane_half - 10, s["cluster"].format(min=fmt(summary["minMs"]), max=fmt(summary["maxMs"])), label_size, DOT_FILL, 700))
        out.append(text(cluster_x + 14, lane_mid - lane_half + 4, s["mean"].format(mean=fmt(summary["meanMs"])), label_size, DOT_FILL))
        mid_gap = (sx(summary["maxMs"]) + dx) / 2
        out.append(text(mid_gap, lane_mid + lane_half + 26, s["margin"].format(margin=fmt(round(margin_ms, 1))), 11, INK, 700, FONT, "middle"))
        out.append(text(dx, plot_top - 14, s["delay_line"].format(delay=summary["serverDelayMs"]), 10, "#b42318", 700, FONT, "end"))
    else:
        out.append(text(tx + 10, plot_top - 14, s["timeout_line"].format(timeout=summary["clientTimeoutMs"]), 11, "#067647", 700))
        out.append(text(cluster_x + 16, lane_mid - lane_half - 12, s["cluster"].format(min=fmt(summary["minMs"]), max=fmt(summary["maxMs"])), label_size, DOT_FILL, 700))
        out.append(text(cluster_x + 16, lane_mid - lane_half + 2, s["mean"].format(mean=fmt(summary["meanMs"])), label_size, DOT_FILL))
        mid_gap = (sx(summary["maxMs"]) + dx) / 2
        out.append(text(mid_gap, lane_mid + 8, s["margin"].format(margin=fmt(round(margin_ms, 1))), 12, INK, 700, FONT, "middle"))
        out.append(text(dx - 8, plot_top - 14, s["delay_line"].format(delay=summary["serverDelayMs"]), 11, "#b42318", 700, FONT, "end"))

    # source line
    source = s["source"].format(date=summary["measuredAt"])
    out.append(text(margin_x, height - (18 if mobile else 16), source, 9, MUTED))

    aria = s["aria"]
    title = s["title"]
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(aria)}">'
        f"<title>{esc(title)}</title>"
        + "".join(out)
        + "</svg>"
    )


def main() -> int:
    summary, values = load()
    outputs = {
        "wiremock-timeout-margin.svg": render(summary, values, "en", mobile=False),
        "wiremock-timeout-margin-mobile.svg": render(summary, values, "en", mobile=True),
        "wiremock-timeout-margin.es.svg": render(summary, values, "es", mobile=False),
        "wiremock-timeout-margin-mobile.es.svg": render(summary, values, "es", mobile=True),
    }
    for name, svg in outputs.items():
        (RESULTS / name).write_text(svg, encoding="utf-8", newline="\n")
    print(f"timeout margin svgs: {len(outputs)} variants rendered")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
