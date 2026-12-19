from __future__ import annotations

import json
import math
import textwrap
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT_DIR = ROOT / "outputs"
CHART_DIR = OUTPUT_DIR / "charts"

COLORS = {
    "ink": "#172033",
    "muted": "#5f6b7a",
    "grid": "#dbe2ea",
    "blue": "#2563eb",
    "green": "#059669",
    "orange": "#ea580c",
    "purple": "#7c3aed",
    "gray": "#94a3b8",
    "panel": "#f8fafc",
}

LANG_COLORS = {"python": COLORS["blue"], "nodejs": COLORS["green"], "java": COLORS["orange"]}
LANG_LABELS = {"python": "Python", "nodejs": "Node.js", "java": "Java"}
PROFILE_COLORS = {"owasp-minimum": COLORS["blue"], "rfc-low-memory": COLORS["purple"]}
TRACE_COLORS = {1: COLORS["blue"], 2: COLORS["green"], 4: COLORS["orange"], 8: COLORS["purple"]}

TEXT = {
    "en": {
        "cost_title": "Work-factor cost changes are measurable, not theoretical",
        "cost_subtitle": "Median milliseconds per hash on one Windows machine. Log scale. These are library measurements on shared hardware, not a language benchmark.",
        "cost_source": "Source: companion benchmark harness, median of {runs} in-process runs after {warmup} warmups, measured {date}. Python bcrypt/argon2 use native bindings; Java uses Bouncy Castle.",
        "memory_title": "Argon2id memory multiplies under concurrent verification",
        "memory_subtitle": "Concurrent verifiers started together in fresh Python processes. RSS delta is measured every 5 ms; wall time excludes process startup.",
        "memory_source": "Source: argon2-cffi 25.1.0 concurrency harness, median of 3 fresh-process trials, measured {date}. Machine: 32 logical cores.",
        "trace_title": "Argon2id memory is transient, but the peak still multiplies",
        "trace_subtitle": "Representative trial closest to the median peak RSS. Elapsed zero is the verifier release barrier; the tail shows 40 ms after hashing.",
        "trace_source": "Source: companion memory-trace harness, 3 fresh-process trials per cell, 1 ms target sampling, measured {date}.",
        "trace_owasp_panel": "OWASP floor: 19 MiB per verification",
        "trace_rfc_panel": "RFC 9106 profile: 64 MiB per verification",
        "trace_time": "elapsed time (ms)",
        "trace_legend": "concurrent verifications",
        "memory_panel": "peak RSS delta (MiB)",
        "wall_panel": "wall time (ms)",
        "concurrency": "concurrent verifications",
        "owasp": "OWASP minimum: 19 MiB, t=2, p=1",
        "rfc": "RFC 9106 profile: 64 MiB, t=3, p=4",
        "ms": "ms",
        "mib": "MiB",
        "algorithm_labels": {"bcrypt": "bcrypt", "argon2id": "Argon2id", "pbkdf2": "PBKDF2-SHA256"},
        "profile_labels": {
            "cost10": "cost 10", "cost12": "cost 12", "cost14": "cost 14",
            "owasp-minimum": "OWASP min", "rfc-low-memory": "RFC 64 MiB", "single-lane-64mib": "64 MiB, p=1",
            "210k": "210k", "owasp-fips": "600k", "1m": "1M",
        },
    },
    "es": {
        "cost_title": "El coste del factor de trabajo se puede medir, no solo teorizar",
        "cost_subtitle": "Mediana en milisegundos por hash en una máquina Windows. Escala logarítmica. Son mediciones de bibliotecas en el mismo hardware, no una competencia entre lenguajes.",
        "cost_source": "Fuente: harness del repositorio companion, mediana de {runs} ejecuciones dentro del proceso tras {warmup} warmups, medido el {date}. bcrypt/argon2 en Python usan bindings nativos; Java usa Bouncy Castle.",
        "memory_title": "La memoria de Argon2id se multiplica con verificaciones concurrentes",
        "memory_subtitle": "Verificadores concurrentes iniciados a la vez en procesos Python nuevos. El delta de RSS se mide cada 5 ms; el tiempo de pared excluye el arranque del proceso.",
        "memory_source": "Fuente: harness de concurrencia con argon2-cffi 25.1.0, mediana de 3 pruebas en procesos nuevos, medido el {date}. Máquina: 32 núcleos lógicos.",
        "trace_title": "La memoria de Argon2id es transitoria, pero el pico sigue multiplicándose",
        "trace_subtitle": "Prueba representativa más cercana a la mediana del pico de RSS. El cero es la barrera de salida de los verificadores; la cola muestra 40 ms después del hash.",
        "trace_source": "Fuente: harness de traza de memoria del companion, 3 pruebas en procesos nuevos por celda, muestreo objetivo de 1 ms, medido el {date}.",
        "trace_owasp_panel": "Piso OWASP: 19 MiB por verificación",
        "trace_rfc_panel": "Perfil RFC 9106: 64 MiB por verificación",
        "trace_time": "tiempo transcurrido (ms)",
        "trace_legend": "verificaciones concurrentes",
        "memory_panel": "pico de RSS (MiB)",
        "wall_panel": "tiempo de pared (ms)",
        "concurrency": "verificaciones concurrentes",
        "owasp": "mínimo OWASP: 19 MiB, t=2, p=1",
        "rfc": "perfil RFC 9106: 64 MiB, t=3, p=4",
        "ms": "ms",
        "mib": "MiB",
        "algorithm_labels": {"bcrypt": "bcrypt", "argon2id": "Argon2id", "pbkdf2": "PBKDF2-SHA256"},
        "profile_labels": {
            "cost10": "coste 10", "cost12": "coste 12", "cost14": "coste 14",
            "owasp-minimum": "mínimo OWASP", "rfc-low-memory": "RFC 64 MiB", "single-lane-64mib": "64 MiB, p=1",
            "210k": "210k", "owasp-fips": "600k", "1m": "1M",
        },
    },
}


def load_json(name: str):
    return json.loads((OUTPUT_DIR / name).read_text(encoding="utf-8"))


def text(x: float, y: float, value: str, size: int = 14, color: str = COLORS["ink"], weight: int = 400, anchor: str = "start") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" '
        f'font-weight="{weight}" text-anchor="{anchor}" font-family="Inter, Segoe UI, Arial, sans-serif">{escape(value)}</text>'
    )


def line(x1: float, y1: float, x2: float, y2: float, color: str = COLORS["grid"], width: float = 1, dash: str | None = None) -> str:
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}"{dash_attr} />'


def circle(x: float, y: float, radius: float, fill: str) -> str:
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{fill}" stroke="white" stroke-width="1.5" />'


def polyline(points: list[tuple[float, float]], color: str, width: float = 2.5, dash: str | None = None) -> str:
    value = " ".join(f"{x:.1f},{y:.1f}" for x, y in points)
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<polyline points="{value}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"{dash_attr} />'


def svg_document(width: int, height: int, body: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">\n'
        f'<rect width="100%" height="100%" fill="white"/>\n'
        + "\n".join(body)
        + "\n</svg>\n"
    )


def add_header(parts: list[str], title: str, subtitle: str, width: int) -> float:
    mobile = width < 700
    title_size = 21 if mobile else 28
    subtitle_size = 11 if mobile else 14
    title_chars = max(28, int((width - 70) / (title_size * 0.54)))
    subtitle_chars = max(50, int((width - 70) / (subtitle_size * 0.55)))
    y = 38 if mobile else 46
    for line_text in textwrap.wrap(title, width=title_chars):
        parts.append(text(36, y, line_text, title_size, weight=700))
        y += title_size + 7
    y += 3
    for line_text in textwrap.wrap(subtitle, width=subtitle_chars):
        parts.append(text(36, y, line_text, subtitle_size, color=COLORS["muted"]))
        y += subtitle_size + 7
    return y - 6


def add_source(parts: list[str], value: str, width: int, height: int) -> None:
    chars = max(52, int((width - 72) / 5.7))
    lines = textwrap.wrap(value, width=chars)
    y = height - 22 - max(0, len(lines) - 1) * 13
    for line_text in lines:
        parts.append(text(36, y, line_text, 10.5, color=COLORS["muted"]))
        y += 13


def write_chart(name: str, lang: str, mobile: bool, content: str) -> None:
    suffix = "-mobile" if mobile else ""
    lang_suffix = ".es" if lang == "es" else ""
    path = CHART_DIR / f"{name}{suffix}{lang_suffix}.svg"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def cost_chart(lang: str, mobile: bool) -> str:
    data = load_json("benchmark-results.json")
    measured_at = data["methodology"]["measuredAt"]
    rows = {
        (row["language"], row["algorithm"], row["profile"]): row
        for row in data["results"]
    }
    profiles = {
        "bcrypt": ["cost10", "cost12", "cost14"],
        "argon2id": ["owasp-minimum", "rfc-low-memory", "single-lane-64mib"],
        "pbkdf2": ["210k", "owasp-fips", "1m"],
    }
    width, height = (400, 1060) if mobile else (1200, 620)
    parts: list[str] = []
    header_bottom = add_header(parts, TEXT[lang]["cost_title"], TEXT[lang]["cost_subtitle"], width)
    min_log, max_log = math.log10(10), math.log10(1000)

    def y_scale(value: float, top: float, panel_h: float) -> float:
        fraction = (math.log10(value) - min_log) / (max_log - min_log)
        return top + panel_h - panel_h * fraction

    def draw_panel(algorithm: str, x0: float, top: float, panel_w: float, panel_h: float, show_ticks: bool) -> None:
        bottom = top + panel_h
        parts.append(text(x0, top - 22, TEXT[lang]["algorithm_labels"][algorithm], 15, weight=700))
        for tick in (10, 100, 1000):
            y = y_scale(tick, top, panel_h)
            parts.append(line(x0, y, x0 + panel_w, y, COLORS["grid"]))
            if show_ticks:
                parts.append(text(x0 - 8, y + 4, f"{tick} ms", 10, color=COLORS["muted"], anchor="end"))
        x_positions = [x0 + panel_w * 0.22, x0 + panel_w * 0.5, x0 + panel_w * 0.78]
        for x, profile in zip(x_positions, profiles[algorithm]):
            parts.append(line(x, top, x, bottom, COLORS["panel"]))
            label = TEXT[lang]["profile_labels"][profile]
            words = label.split()
            if len(words) > 2:
                label_lines = [" ".join(words[:2]), " ".join(words[2:])]
            else:
                label_lines = [label]
            for line_index, label_line in enumerate(label_lines):
                parts.append(text(x, bottom + 19 + line_index * 12, label_line, 10, color=COLORS["muted"], anchor="middle"))
        for language in ("python", "nodejs", "java"):
            points = []
            for x, profile in zip(x_positions, profiles[algorithm]):
                row = rows[(language, algorithm, profile)]
                points.append((x, y_scale(row["median_ms"], top, panel_h)))
            parts.append(polyline(points, LANG_COLORS[language], 2.4))
            for x, y in points:
                parts.append(circle(x, y, 4.5, LANG_COLORS[language]))

    if mobile:
        panel_w, panel_h = 285, 190
        x0 = 74
        top = int(header_bottom + 58)
        for index, algorithm in enumerate(("bcrypt", "argon2id", "pbkdf2")):
            draw_panel(algorithm, x0, top + index * 255, panel_w, panel_h, True)
        last_panel_bottom = top + 2 * 255 + panel_h
        x_axis_bottom = last_panel_bottom + 31
        legend_y = x_axis_bottom + 42
        height = max(height, legend_y + 96)
    else:
        panel_w, panel_h = 310, 295
        top = int(max(165, header_bottom + 58))
        for index, algorithm in enumerate(("bcrypt", "argon2id", "pbkdf2")):
            x0 = 88 + index * 365
            draw_panel(algorithm, x0, top, panel_w, panel_h, index == 0)
        legend_y = height - 82

    legend_x = 42
    for language in ("python", "nodejs", "java"):
        parts.append(line(legend_x, legend_y - 4, legend_x + 28, legend_y - 4, LANG_COLORS[language], 3))
        parts.append(circle(legend_x + 14, legend_y - 4, 4, LANG_COLORS[language]))
        parts.append(text(legend_x + 36, legend_y, LANG_LABELS[language], 12))
        legend_x += 112 if mobile else 155
    add_source(parts, TEXT[lang]["cost_source"].format(date=measured_at, runs=data["methodology"]["runs"], warmup=data["methodology"]["warmup"]), width, height)
    return svg_document(width, height, parts)


def concurrency_chart(lang: str, mobile: bool) -> str:
    data = load_json("argon2-concurrency.json")
    measured_at = data["methodology"]["measuredAt"]
    rows = {(row["profile"], row["concurrency"]): row for row in data["results"]}
    concurrencies = [1, 2, 4, 8]
    width, height = (400, 960) if mobile else (1200, 620)
    parts: list[str] = []
    header_bottom = add_header(parts, TEXT[lang]["memory_title"], TEXT[lang]["memory_subtitle"], width)

    def draw_panel(
        title: str,
        metric: str,
        y_max: float,
        x0: float,
        top: float,
        panel_w: float,
        panel_h: float,
        theoretical: bool,
    ) -> None:
        bottom = top + panel_h
        parts.append(text(x0, top - 22, title, 15, weight=700))

        def y_scale(value: float) -> float:
            return bottom - panel_h * value / y_max

        steps = 5
        for index in range(steps + 1):
            value = y_max * index / steps
            y = y_scale(value)
            parts.append(line(x0, y, x0 + panel_w, y, COLORS["grid"]))
            label = f"{value:.0f}"
            parts.append(text(x0 - 8, y + 4, label, 10, color=COLORS["muted"], anchor="end"))
        x_positions = [x0 + panel_w * (0.14 + 0.24 * index) for index in range(4)]
        for x, concurrency in zip(x_positions, concurrencies):
            parts.append(text(x, bottom + 22, str(concurrency), 11, color=COLORS["muted"], anchor="middle"))
        parts.append(text(x0 + panel_w / 2, bottom + 45, TEXT[lang]["concurrency"], 11, color=COLORS["muted"], anchor="middle"))

        for profile in ("owasp-minimum", "rfc-low-memory"):
            color = PROFILE_COLORS[profile]
            points = []
            theoretical_points = []
            for x, concurrency in zip(x_positions, concurrencies):
                row = rows[(profile, concurrency)]
                points.append((x, y_scale(row[metric])))
                if theoretical:
                    theoretical_points.append((x, y_scale(row["theoreticalPayloadMiB"])))
            if theoretical:
                parts.append(polyline(theoretical_points, COLORS["gray"], 1.7, "4 4"))
            parts.append(polyline(points, color, 2.7))
            for x, y in points:
                parts.append(circle(x, y, 4.5, color))
            final_value = rows[(profile, 8)][metric]
            parts.append(text(x_positions[-1] + 9, points[-1][1] + 4, f"{final_value:.0f}", 11, color=color, weight=700))

    if mobile:
        panel_w, panel_h = 285, 230
        x0 = 74
        top = int(header_bottom + 62)
        second_panel_top = top + 345
        draw_panel(TEXT[lang]["memory_panel"], "peakRssDeltaMiBMedian", 550, x0, top, panel_w, panel_h, True)
        draw_panel(TEXT[lang]["wall_panel"], "wallMsMedian", 120, x0, second_panel_top, panel_w, panel_h, False)
        x_axis_bottom = second_panel_top + panel_h + 45
        legend_y = x_axis_bottom + 30
        height = max(height, legend_y + 112)
    else:
        panel_w, panel_h = 455, 300
        top = int(max(165, header_bottom + 62))
        draw_panel(TEXT[lang]["memory_panel"], "peakRssDeltaMiBMedian", 550, 100, top, panel_w, panel_h, True)
        draw_panel(TEXT[lang]["wall_panel"], "wallMsMedian", 120, 690, top, panel_w, panel_h, False)
        legend_y = height - 76

    legend_entries = [
        ("owasp-minimum", TEXT[lang]["owasp"], PROFILE_COLORS["owasp-minimum"], None),
        ("rfc-low-memory", TEXT[lang]["rfc"], PROFILE_COLORS["rfc-low-memory"], None),
        ("theoretical", "theoretical memory footprint" if lang == "en" else "huella de memoria teórica", COLORS["gray"], "4 4"),
    ]
    for index, (_, label, color, dash) in enumerate(legend_entries):
        if mobile:
            legend_x = 34
            item_y = legend_y + index * 20
        elif index < 2:
            legend_x = 42 + index * 390
            item_y = legend_y
        else:
            legend_x = 42
            item_y = legend_y + 27
        parts.append(line(legend_x, item_y - 4, legend_x + 28, item_y - 4, color, 3 if dash is None else 2, dash))
        if dash is None:
            parts.append(circle(legend_x + 14, item_y - 4, 4, color))
        parts.append(text(legend_x + 36, item_y, label, 11.5, color=COLORS["muted"] if dash else COLORS["ink"]))
    add_source(parts, TEXT[lang]["memory_source"].format(date=measured_at), width, height)
    return svg_document(width, height, parts)


def memory_trace_chart(lang: str, mobile: bool) -> str:
    data = load_json("argon2-memory-trace.json")
    measured_at = data["methodology"]["measuredAt"]
    rows = {(row["profile"], row["concurrency"]): row for row in data["results"]}
    concurrencies = [1, 2, 4, 8]
    width, height = (400, 1000) if mobile else (1200, 620)
    parts: list[str] = []
    header_bottom = add_header(parts, TEXT[lang]["trace_title"], TEXT[lang]["trace_subtitle"], width)

    def draw_profile_panel(profile: str, title: str, x0: float, top: float, panel_w: float, panel_h: float) -> None:
        bottom = top + panel_h
        profile_rows = [rows[(profile, concurrency)] for concurrency in concurrencies]
        max_elapsed = max(point["elapsedMs"] for row in profile_rows for point in row["memoryTrace"])
        max_memory = max(row["peakRssDeltaMiBMedian"] for row in profile_rows)
        x_max = math.ceil((max_elapsed + 4) / 20) * 20
        y_max = math.ceil((max_memory * 1.08) / 25) * 25
        parts.append(text(x0, top - 22, title, 14, weight=700))

        def x_scale(value: float) -> float:
            return x0 + panel_w * value / x_max

        def y_scale(value: float) -> float:
            return bottom - panel_h * value / y_max

        for index in range(6):
            value = y_max * index / 5
            y = y_scale(value)
            parts.append(line(x0, y, x0 + panel_w, y, COLORS["grid"]))
            parts.append(text(x0 - 8, y + 4, f"{value:.0f}", 10, color=COLORS["muted"], anchor="end"))
        for index in range(5):
            value = x_max * index / 4
            x = x_scale(value)
            parts.append(line(x, top, x, bottom, COLORS["panel"]))
            parts.append(text(x, bottom + 20, f"{value:.0f}", 10, color=COLORS["muted"], anchor="middle"))
        parts.append(text(x0 + panel_w / 2, bottom + 43, TEXT[lang]["trace_time"], 11, color=COLORS["muted"], anchor="middle"))
        parts.append(text(x0 - 48, top - 8, TEXT[lang]["mib"], 10, color=COLORS["muted"]))

        for concurrency in concurrencies:
            row = rows[(profile, concurrency)]
            points = [
                (x_scale(point["elapsedMs"]), y_scale(max(0, point["rssDeltaMiB"])))
                for point in row["memoryTrace"]
            ]
            parts.append(polyline(points, TRACE_COLORS[concurrency], 2.5))

    if mobile:
        panel_w, panel_h = 288, 245
        x0 = 72
        first_top = int(header_bottom + 60)
        second_top = first_top + 355
        draw_profile_panel("owasp-minimum", TEXT[lang]["trace_owasp_panel"], x0, first_top, panel_w, panel_h)
        draw_profile_panel("rfc-low-memory", TEXT[lang]["trace_rfc_panel"], x0, second_top, panel_w, panel_h)
        x_axis_bottom = second_top + panel_h + 43
        legend_y = x_axis_bottom + 34
        height = max(height, legend_y + 112)
    else:
        panel_w, panel_h = 455, 300
        top = int(max(165, header_bottom + 60))
        draw_profile_panel("owasp-minimum", TEXT[lang]["trace_owasp_panel"], 100, top, panel_w, panel_h)
        draw_profile_panel("rfc-low-memory", TEXT[lang]["trace_rfc_panel"], 690, top, panel_w, panel_h)
        legend_y = height - 82

    parts.append(text(42, legend_y - 20, TEXT[lang]["trace_legend"], 11, color=COLORS["muted"], weight=700))
    for index, concurrency in enumerate(concurrencies):
        if mobile:
            legend_x = 42 + (index % 2) * 150
            item_y = legend_y + (index // 2) * 22
        else:
            legend_x = 42 + index * 110
            item_y = legend_y
        color = TRACE_COLORS[concurrency]
        parts.append(line(legend_x, item_y - 4, legend_x + 28, item_y - 4, color, 3))
        parts.append(text(legend_x + 36, item_y, str(concurrency), 11.5))

    add_source(parts, TEXT[lang]["trace_source"].format(date=measured_at), width, height)
    return svg_document(width, height, parts)


def main() -> None:
    for lang in ("en", "es"):
        for mobile in (False, True):
            write_chart("password-hashing-cost-scaling", lang, mobile, cost_chart(lang, mobile))
            write_chart("password-hashing-argon2-concurrency", lang, mobile, concurrency_chart(lang, mobile))
            write_chart("password-hashing-argon2-memory-trace", lang, mobile, memory_trace_chart(lang, mobile))
    print(f"wrote charts in {CHART_DIR}")


if __name__ == "__main__":
    main()
