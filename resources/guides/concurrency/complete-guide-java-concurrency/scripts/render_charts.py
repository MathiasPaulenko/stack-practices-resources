#!/usr/bin/env python3
"""Render the guide's SVG charts from the measured CSV artifacts."""

import argparse
import csv
import json
import math
import re
import statistics
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"
DEFAULT_OUT = ARTIFACTS / "charts"

INK = "#0f172a"
MUTED = "#64748b"
GRID = "#e2e8f0"
TRACK = "#f1f5f9"
BLUE = "#2563eb"
LIGHT_BLUE = "#60a5fa"
ORANGE = "#f97316"
GREEN = "#059669"
RED = "#dc2626"
PURPLE = "#7c3aed"


def read_csv(name):
    with (ARTIFACTS / name).open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def methodology():
    return json.loads((ARTIFACTS / "methodology.json").read_text(encoding="utf-8"))


def artifact_source(name):
    try:
        directory = ARTIFACTS.relative_to(ROOT).as_posix()
    except ValueError:
        directory = ARTIFACTS.as_posix()
    return f"{directory}/{name}"


def jdk_version(meta, key):
    version = meta.get("jdk", {}).get(key, "")
    match = re.search(r'version "([^"]+)"', version)
    return match.group(1) if match else key


def median_by(rows, keys, field):
    grouped = {}
    for row in rows:
        key = tuple(row[item] for item in keys)
        grouped.setdefault(key, []).append(row)
    return {
        key: {
            "median": statistics.median(float(row[field]) for row in values),
            "values": [float(row[field]) for row in values],
            "rows": values,
        }
        for key, values in grouped.items()
    }


def text(x, y, value, size=11, fill=MUTED, weight=None, anchor=None):
    attrs = [
        f'x="{round(x, 2)}"', f'y="{round(y, 2)}"', 'font-family="Inter,Arial,sans-serif"',
        f'font-size="{size}"', f'fill="{fill}"'
    ]
    if weight:
        attrs.append(f'font-weight="{weight}"')
    if anchor:
        attrs.append(f'text-anchor="{anchor}"')
    return f"<text {' '.join(attrs)}>{escape(str(value))}</text>"


def line(x1, y1, x2, y2, stroke=GRID, width=1, dash=None):
    attrs = [
        f'x1="{round(x1, 2)}"', f'y1="{round(y1, 2)}"', f'x2="{round(x2, 2)}"', f'y2="{round(y2, 2)}"',
        f'stroke="{stroke}"', f'stroke-width="{width}"'
    ]
    if dash:
        attrs.append(f'stroke-dasharray="{dash}"')
    return f"<line {' '.join(attrs)}/>"


def rect(x, y, width, height, fill, rx=3, opacity=None):
    attrs = [
        f'x="{round(x, 2)}"', f'y="{round(y, 2)}"', f'width="{round(max(width, 0), 2)}"',
        f'height="{height}"', f'rx="{rx}"', f'fill="{fill}"'
    ]
    if opacity is not None:
        attrs.append(f'fill-opacity="{opacity}"')
    return f"<rect {' '.join(attrs)}/>"


def svg(width, height, title, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
        f'role="img" aria-label="{escape(title)}"><rect width="100%" height="100%" fill="#fff"/>{body}</svg>'
    )


def chart_name(base, lang, mobile):
    return f"{base}{'-mobile' if mobile else ''}{'.es' if lang == 'es' else ''}.svg"


def write_chart(out_dir, name, width, height, title, body):
    path = out_dir / name
    path.write_text(svg(width, height, title, body), encoding="utf-8")


def decimal(value, lang, digits=0):
    rendered = f"{value:.{digits}f}"
    return rendered.replace(".", ",") if lang == "es" else rendered


def integer(value, lang="en"):
    rendered = f"{int(round(value)):,}"
    return rendered.replace(",", ".") if lang == "es" else rendered


def header(width, title, subtitle, mobile):
    return [
        text(20, 34, title, size=17 if mobile else 21, fill=INK, weight=700),
        text(20, 58, subtitle, size=10 if mobile else 11),
    ]


def bar_row(parts, x, y, width, label, value, maximum, color, value_text, bar_height=18):
    label_width = 112 if width < 310 else 132
    bar_x = x + label_width
    bar_width = width - label_width - 74
    scaled = bar_width * (value / maximum) if maximum else 0
    parts.append(text(x, y + 14, label, size=10, fill=INK, weight=600))
    parts.append(rect(bar_x, y, bar_width, bar_height, TRACK, rx=4))
    parts.append(rect(bar_x, y, max(scaled, 2), bar_height, color, rx=4))
    parts.append(text(bar_x + bar_width + 8, y + 14, value_text, size=10, fill=INK, weight=600))


def log_bar_row(parts, x, y, width, label, value, min_log, max_log, color, value_text):
    label_width = 108 if width < 310 else 128
    bar_x = x + label_width
    bar_width = width - label_width - 84
    fraction = (math.log10(value) - min_log) / (max_log - min_log)
    scaled = max(2, bar_width * max(fraction, 0.02))
    parts.append(text(x, y + 14, label, size=10, fill=INK, weight=600))
    parts.append(rect(bar_x, y, bar_width, 18, TRACK, rx=4))
    parts.append(rect(bar_x, y, scaled, 18, color, rx=4))
    parts.append(text(bar_x + bar_width + 8, y + 14, value_text, size=10, fill=INK, weight=600))


def footer(parts, width, height, note, source, mobile):
    parts.append(text(20, height - 20, note, size=9 if mobile else 10))
    if not mobile:
        parts.append(text(width - 20, height - 20, source, size=9, anchor="end"))


def localized(lang, en, es):
    return es if lang == "es" else en


def render_io(meta, out_dir, lang="en", mobile=False):
    rows = median_by(read_csv("io-results.csv"), ["executor", "serverLimit"], "throughputPerSecond")
    unlimited_fixed = rows[("fixed", "0")]
    unlimited_virtual = rows[("virtual", "0")]
    limited = [
        rows[("fixed", "16")],
        rows[("virtual", "16")],
        rows[("virtualBounded", "16")],
    ]

    width = 430 if mobile else 920
    height = 500 if mobile else 330
    full_title = localized(lang,
        "Virtual threads remove thread cost, not downstream capacity",
        "Los virtual threads quitan coste de hilos, no capacidad del downstream")
    mobile_title = localized(lang,
        "Virtual threads don't add downstream capacity",
        "Virtual threads no amplían downstream")
    title = mobile_title if mobile else full_title
    subtitle = localized(lang,
        f"300 tasks × 50 ms simulated downstream · JDK 21 bytecode · measured {meta['measuredAt']}",
        f"300 tareas × 50 ms de downstream simulado · bytecode JDK 21 · medido {meta['measuredAt']}")
    if mobile:
        subtitle = localized(lang,
            f"300 tasks × 50 ms · JDK 21 bytecode · measured {meta['measuredAt']}",
            f"300 tareas × 50 ms · bytecode JDK 21 · medido {meta['measuredAt']}")
    note = localized(lang,
        "With a 16-permit downstream cap, throughput converges; the difference is how much work is allowed to pile up in flight.",
        "Con un límite downstream de 16 permisos, el throughput converge; la diferencia es cuánto trabajo se acumula en vuelo.")
    if mobile:
        note = localized(lang,
            "Server cap 16: throughput converges; in-flight work is the difference.",
            "Límite 16: el throughput converge; la diferencia es el trabajo en vuelo.")
    source = f"Source: {artifact_source('io-results.csv')}" if lang == "en" else f"Fuente: {artifact_source('io-results.csv')}"

    parts = header(width, title, subtitle, mobile)
    panel_w = width - 48 if mobile else 390
    panel_y = 92
    left_x = 24
    right_x = 24 if mobile else 500
    right_y = 306 if mobile else panel_y

    parts.append(text(left_x, panel_y, localized(lang, "No server cap: batch throughput", "Sin límite de servidor: throughput del lote"), size=11, fill=INK, weight=700))
    max_unlimited = unlimited_virtual["median"]
    labels = [
        localized(lang, "fixed pool (32)", "pool fijo (32)"),
        localized(lang, "virtual per task", "virtual por tarea"),
    ]
    for index, (row, label, color) in enumerate(((unlimited_fixed, labels[0], BLUE), (unlimited_virtual, labels[1], ORANGE))):
        bar_row(parts, left_x, panel_y + 14 + index * 48, panel_w, label, row["median"], max_unlimited, color,
                f"{integer(row['median'], lang)}/s")
    annotation = localized(lang,
        "Virtual threads win when the downstream really can absorb 256 concurrent calls.",
        "Los virtual threads ganan cuando el downstream sí puede absorber 256 llamadas concurrentes.")
    if mobile:
        annotation = localized(lang,
            "Virtual wins only if downstream can absorb the fan-out.",
            "Virtual gana solo si el downstream absorbe el fan-out.")
    parts.append(text(left_x, panel_y + 118, annotation, size=10))

    parts.append(text(right_x, right_y, localized(lang, "Server cap 16: peak in-flight calls", "Límite de servidor 16: pico de llamadas en vuelo"), size=11, fill=INK, weight=700))
    limited_labels = [
        localized(lang, "fixed pool", "pool fijo"),
        localized(lang, "virtual unbounded", "virtual sin acotar"),
        localized(lang, "virtual + semaphore", "virtual + semáforo"),
    ]
    colors = [BLUE, ORANGE, GREEN]
    inflight_values = [
        statistics.median(float(source["serverMaxInFlight"]) for source in row["rows"])
        for row in limited
    ]
    throughput = [row["median"] for row in limited]
    for index, label in enumerate(limited_labels):
        y = right_y + 14 + index * 48
        bar_row(parts, right_x, y, panel_w, label, inflight_values[index], 256, colors[index], str(int(round(inflight_values[index]))))
        parts.append(text(right_x + panel_w - 74, y + 32, f"≈{integer(throughput[index], lang)}/s", size=9, fill=MUTED))

    footer(parts, width, height, note, source, mobile)
    write_chart(out_dir, chart_name("java-concurrency-io-downstream", lang, mobile), width, height, title, "".join(parts))


def render_pinning(meta, out_dir, lang="en", mobile=False):
    rows = median_by(read_csv("pinning-results.csv"), ["jdk", "lock"], "throughputPerSecond")
    ordered = [
        (("21", "synchronized"), RED),
        (("21", "reentrant"), BLUE),
        (("25", "synchronized"), GREEN),
        (("25", "reentrant"), PURPLE),
    ]
    width = 430 if mobile else 920
    height = 330 if mobile else 320
    full_title = localized(lang,
        "JEP 491 closes the synchronized pinning gap",
        "JEP 491 cierra la brecha de pinning de synchronized")
    mobile_title = localized(lang,
        "JEP 491 closes the pinning gap",
        "JEP 491 cierra la brecha de pinning")
    title = mobile_title if mobile else full_title
    jdk21 = jdk_version(meta, "21")
    jdk25 = jdk_version(meta, "25")
    subtitle = localized(lang,
        f"Same bytecode, blocking socket calls, 128 shards · measured {meta['measuredAt']} on JDK {jdk21} and {jdk25}",
        f"Mismo bytecode, llamadas bloqueantes por socket, 128 shards · medido {meta['measuredAt']} en JDK {jdk21} y {jdk25}")
    if mobile:
        subtitle = localized(lang,
            f"Same bytecode · blocking sockets · JDK 21 vs 25 · measured {meta['measuredAt']}",
            f"Mismo bytecode · sockets bloqueantes · JDK 21 vs 25 · medido {meta['measuredAt']}")
    note = localized(lang,
        "This measures one socket-bound workload. Native or FFM frames can still pin a carrier thread on modern JDKs.",
        "Mide una sola carga ligada a sockets. Los frames nativos o FFM todavía pueden pinear un carrier thread en JDK modernos.")
    if mobile:
        note = localized(lang,
            "Socket workload only; native or FFM frames can still pin.",
            "Solo carga de sockets; los frames nativos o FFM aún pueden pinear.")
    source = f"Source: {artifact_source('pinning-results.csv')}" if lang == "en" else f"Fuente: {artifact_source('pinning-results.csv')}"

    parts = header(width, title, subtitle, mobile)
    panel_w = width - 48 if mobile else 820
    x = 24
    y = 92
    maximum = max(rows[key]["median"] for key, _ in ordered)
    for index, (key, color) in enumerate(ordered):
        jdk, lock = key
        lock_label = "synchronized" if lock == "synchronized" else "ReentrantLock"
        label = f"JDK {jdk} · {lock_label}"
        bar_row(parts, x, y + index * 52, panel_w, label, rows[key]["median"], maximum, color,
                f"{integer(rows[key]['median'], lang)}/s")
        active = statistics.median(float(row["serverMaxActive"]) for row in rows[key]["rows"])
        parts.append(text(x + panel_w - 70, y + index * 52 + 34, localized(lang, f"peak {int(active)}", f"pico {int(active)}"), size=9))
    footer(parts, width, height, note, source, mobile)
    write_chart(out_dir, chart_name("java-concurrency-pinning-jep491", lang, mobile), width, height, title, "".join(parts))


def render_backpressure(meta, out_dir, lang="en", mobile=False):
    rows = read_csv("backpressure-results.csv")
    grouped = {}
    for row in rows:
        grouped.setdefault(row["mode"], []).append(row)
    stats = {}
    for mode, values in grouped.items():
        stats[mode] = {
            "queue": statistics.median(float(row["maxQueueDepth"]) for row in values),
            "producer": statistics.median(float(row["producerMs"]) for row in values),
            "wall": statistics.median(float(row["wallMs"]) for row in values),
            "callerRuns": statistics.median(float(row["callerRuns"]) for row in values),
        }

    width = 430 if mobile else 920
    height = 520 if mobile else 330
    full_title = localized(lang,
        "A bounded queue moves pressure to the producer",
        "Una cola acotada traslada la presión al productor")
    mobile_title = localized(lang,
        "Bounded queues move pressure upstream",
        "Las colas acotadas frenan al productor")
    title = mobile_title if mobile else full_title
    subtitle = localized(lang,
        f"300 latency-sensitive tasks · pool 4–8 · measured {meta['measuredAt']}",
        f"300 tareas sensibles a latencia · pool 4–8 · medido {meta['measuredAt']}")
    if mobile:
        subtitle = localized(lang,
            f"300 tasks · pool 4–8 · measured {meta['measuredAt']}",
            f"300 tareas · pool 4–8 · medido {meta['measuredAt']}")
    unbounded_wall = integer(stats["unbounded"]["wall"], lang)
    bounded_producer = integer(stats["bounded"]["producer"], lang)
    bounded_wall = integer(stats["bounded"]["wall"], lang)
    note = localized(lang,
        f"The unbounded pool took {unbounded_wall} ms here despite fast submission; bounded submission cost {bounded_producer} ms but finished in {bounded_wall} ms.",
        f"El pool sin acotar tardó {unbounded_wall} ms aunque el envío fue rápido; el envío acotado costó {bounded_producer} ms pero terminó en {bounded_wall} ms.")
    if mobile:
        note = localized(lang,
            f"Unbounded wall {unbounded_wall} ms; bounded finished in {bounded_wall} ms.",
            f"Sin acotar: {unbounded_wall} ms; acotada terminó en {bounded_wall} ms.")
    source = f"Source: {artifact_source('backpressure-results.csv')}" if lang == "en" else f"Fuente: {artifact_source('backpressure-results.csv')}"

    parts = header(width, title, subtitle, mobile)
    panel_w = width - 48 if mobile else 390
    left_x = 24
    right_x = 24 if mobile else 500
    top_y = 92
    right_y = 310 if mobile else top_y
    labels = {
        "unbounded": localized(lang, "unbounded queue", "cola sin acotar"),
        "bounded": localized(lang, "bounded queue 32", "cola acotada 32"),
    }

    parts.append(text(left_x, top_y, localized(lang, "Peak queued work", "Trabajo máximo en cola"), size=11, fill=INK, weight=700))
    for index, (mode, color) in enumerate((("unbounded", RED), ("bounded", GREEN))):
        y = top_y + 14 + index * 58
        bar_row(parts, left_x, y, panel_w, labels[mode], stats[mode]["queue"], 296, color, str(int(stats[mode]["queue"])))
        parts.append(text(left_x + panel_w - 74, y + 34, localized(lang,
            f"wall {integer(stats[mode]['wall'], lang)} ms", f"total {integer(stats[mode]['wall'], lang)} ms"), size=9))

    parts.append(text(right_x, right_y, localized(lang, "Producer submission time", "Tiempo de envío del productor"), size=11, fill=INK, weight=700))
    max_producer = stats["bounded"]["producer"]
    for index, (mode, color) in enumerate((("unbounded", RED), ("bounded", GREEN))):
        y = right_y + 14 + index * 58
        extra = localized(lang,
            f"{int(stats[mode]['callerRuns'])} caller-runs",
            f"{int(stats[mode]['callerRuns'])} caller-runs")
        bar_row(parts, right_x, y, panel_w, labels[mode], stats[mode]["producer"], max_producer, color,
                f"{integer(stats[mode]['producer'], lang)} ms")
        parts.append(text(right_x + panel_w - 74, y + 34, extra, size=9))

    footer(parts, width, height, note, source, mobile)
    write_chart(out_dir, chart_name("java-concurrency-queue-backpressure", lang, mobile), width, height, title, "".join(parts))


def render_contention(meta, out_dir, lang="en", mobile=False):
    rows = median_by(read_csv("contention-results.csv"), ["counter"], "opsPerSecond")
    ordered = [
        (("synchronized",), RED, "synchronized"),
        (("atomic",), BLUE, "AtomicLong"),
        (("adder",), GREEN, "LongAdder"),
    ]
    width = 430 if mobile else 920
    height = 300 if mobile else 290
    full_title = localized(lang,
        "LongAdder wins when contention is the workload",
        "LongAdder gana cuando la contención es la carga")
    mobile_title = localized(lang,
        "LongAdder under a hot counter",
        "LongAdder con un contador caliente")
    title = mobile_title if mobile else full_title
    subtitle = localized(lang,
        f"8 threads incrementing one hot counter · median of 5 rounds · measured {meta['measuredAt']}",
        f"8 hilos incrementando un único contador caliente · mediana de 5 rondas · medido {meta['measuredAt']}")
    if mobile:
        subtitle = localized(lang,
            f"8 threads · median of 5 rounds · measured {meta['measuredAt']}",
            f"8 hilos · mediana de 5 rondas · medido {meta['measuredAt']}")
    note = localized(lang,
        "Log scale. This is a hot-counter microbenchmark, not a general verdict on locks or atomic types.",
        "Escala logarítmica. Es un microbenchmark de contador caliente, no un veredicto general sobre locks o tipos atómicos.")
    if mobile:
        note = localized(lang,
            "Log scale; a hot-counter microbenchmark, not a universal verdict.",
            "Escala logarítmica; contador caliente, no un veredicto universal.")
    source = f"Source: {artifact_source('contention-results.csv')}" if lang == "en" else f"Fuente: {artifact_source('contention-results.csv')}"

    parts = header(width, title, subtitle, mobile)
    panel_w = width - 48 if mobile else 820
    x = 24
    y = 92
    values = [rows[key]["median"] for key, _, _ in ordered]
    min_log = math.floor(math.log10(min(values))) - 0.15
    max_log = math.ceil(math.log10(max(values))) + 0.15
    for index, (key, color, label) in enumerate(ordered):
        millions = rows[key]["median"] / 1_000_000
        value_label = localized(lang, f"{integer(millions, lang)}M ops/s", f"{integer(millions, lang)} M ops/s")
        log_bar_row(parts, x, y + index * 54, panel_w, label, rows[key]["median"], min_log, max_log, color, value_label)
        low = min(rows[key]["values"]) / 1_000_000
        high = max(rows[key]["values"]) / 1_000_000
        parts.append(text(x + panel_w - 70, y + index * 54 + 34, localized(lang,
            f"range {integer(low, lang)}–{integer(high, lang)}M",
            f"rango {integer(low, lang)}–{integer(high, lang)} M"), size=9))
    footer(parts, width, height, note, source, mobile)
    write_chart(out_dir, chart_name("java-concurrency-counter-contention", lang, mobile), width, height, title, "".join(parts))


def main():
    global ARTIFACTS
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts-dir", type=Path, default=ARTIFACTS, help="directory containing the CSV artifacts and methodology.json")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()

    ARTIFACTS = args.artifacts_dir if args.artifacts_dir.is_absolute() else ROOT / args.artifacts_dir
    output_dir = args.output_dir if args.output_dir.is_absolute() else ROOT / args.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    meta = methodology()
    for lang in ("en", "es"):
        for mobile in (False, True):
            render_io(meta, output_dir, lang, mobile)
            render_pinning(meta, output_dir, lang, mobile)
            render_backpressure(meta, output_dir, lang, mobile)
            render_contention(meta, output_dir, lang, mobile)
    print(f"wrote charts in {output_dir}")


if __name__ == "__main__":
    main()
