#!/usr/bin/env python3
"""Render the measured etcd/Cassandra partition events as bilingual SVG timelines."""

from __future__ import annotations

import argparse
import csv
import html
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
CARD = "#f7f9fc"
RED = "#dc2626"
GREEN = "#0f766e"
AMBER = "#d97706"
BLUE = "#2563eb"
PARTITION = "#fee2e2"

LABELS = {
    "en": {
        "title": "CAP partition behavior measured locally",
        "subtitle": "Two Docker drills run on the same day: etcd protects consensus; Cassandra accepts divergent writes and reconciles later",
        "etcd": "etcd 3.5.16: quorum side continues, minority cannot confirm",
        "cassandra": "Cassandra 5.0.3: both sides accept ONE writes, repair resolves by timestamp",
        "partition": "partition",
        "heal": "heal",
        "seconds": "seconds since partition start (panel-local scale)",
        "footer": "Measured {date} · local Docker Desktop · transcripts and CSVs in the companion repository",
        "accepted": "accepted/current",
        "stale": "stale/divergent",
        "failed": "rejected/failed",
        "repair": "repair",
        "events": "Key events",
    },
    "es": {
        "title": "Comportamiento CAP medido localmente bajo partición",
        "subtitle": "Dos drills Docker del mismo día: etcd protege el consenso; Cassandra acepta escrituras divergentes y reconcilia después",
        "etcd": "etcd 3.5.16: el lado con quorum continúa, la minoría no confirma",
        "cassandra": "Cassandra 5.0.3: ambos lados aceptan escrituras ONE y repair resuelve por timestamp",
        "partition": "partición",
        "heal": "reconexión",
        "seconds": "segundos desde el inicio de la partición (escala por panel)",
        "footer": "Medido el {date} · Docker Desktop local · transcripts y CSVs en el repositorio companion",
        "accepted": "aceptado/actual",
        "stale": "stale/divergente",
        "failed": "rechazado/fallido",
        "repair": "repair",
        "events": "Eventos clave",
    },
}

EVENT_LABELS = {
    "en": {
        "baseline-write": "baseline write",
        "majority-write": "majority write accepted",
        "minority-linearizable-read": "minority linearizable read times out",
        "minority-serializable-read": "minority serializable read is stale",
        "minority-write": "minority write rejected",
        "healed-serializable-read": "healed member catches up",
        "majority-one-write": "majority ONE write accepted",
        "minority-one-write": "minority ONE write accepted",
        "majority-one-read": "majority reads majority-write",
        "minority-one-read": "minority reads minority-write",
        "minority-quorum-write": "minority QUORUM write fails",
        "majority-quorum-read": "majority QUORUM read succeeds",
        "post-heal-majority-read": "post-heal majority read",
        "post-heal-minority-read": "post-heal minority read",
        "nodetool-repair": "nodetool repair",
        "final-cap-cassandra1-read": "cassandra1 converges",
        "final-cap-cassandra3-read": "cassandra3 converges",
    },
    "es": {
        "baseline-write": "escritura baseline",
        "majority-write": "escritura mayoritaria aceptada",
        "minority-linearizable-read": "lectura linearizable minoritaria expira",
        "minority-serializable-read": "lectura serializable minoritaria queda stale",
        "minority-write": "escritura minoritaria rechazada",
        "healed-serializable-read": "el miembro reconectado se pone al día",
        "majority-one-write": "escritura ONE mayoritaria aceptada",
        "minority-one-write": "escritura ONE minoritaria aceptada",
        "majority-one-read": "la mayoría lee majority-write",
        "minority-one-read": "la minoría lee minority-write",
        "minority-quorum-write": "falla escritura QUORUM minoritaria",
        "majority-quorum-read": "lectura QUORUM mayoritaria funciona",
        "post-heal-majority-read": "lectura mayoritaria tras reconectar",
        "post-heal-minority-read": "lectura minoritaria tras reconectar",
        "nodetool-repair": "nodetool repair",
        "final-cap-cassandra1-read": "cassandra1 converge",
        "final-cap-cassandra3-read": "cassandra3 converge",
    },
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def text(x: float, y: float, value: object, size: float = 12, weight: int = 400, fill: str = INK, anchor: str = "start") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="Inter, Arial, sans-serif" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def wrap_text(value: str, width: int) -> list[str]:
    words = value.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) > width and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def load_events() -> tuple[list[dict[str, str]], str]:
    rows: list[dict[str, str]] = []
    for name in ["etcd-partition-events.csv", "cassandra-partition-events.csv"]:
        with (RESULTS / name).open(encoding="utf-8", newline="") as handle:
            rows.extend(csv.DictReader(handle))
    if not rows:
        raise RuntimeError("no partition event rows found")
    dates = {row["measured_at"][:10] for row in rows if row.get("measured_at")}
    measured_date = sorted(dates)[0] if dates else "unknown-date"
    return rows, measured_date


def event_color(row: dict[str, str]) -> str:
    event = row["event"]
    if "repair" in event:
        return BLUE
    if row["result"] != "success":
        return RED
    if any(token in event for token in ["serializable-read", "one-read", "post-heal"]):
        return AMBER
    return GREEN


def panel(rows: list[dict[str, str]], experiment: str, lang: str, mobile: bool, x0: float, y0: float, width: float, number_offset: int = 0) -> tuple[list[str], float, list[str]]:
    labels = LABELS[lang]
    event_rows = [row for row in rows if row["experiment"] == experiment]
    start = float(next(row["elapsed_s"] for row in event_rows if row["event"] == "partition-start"))
    heal_row = next(row for row in event_rows if row["event"] == "partition-heal")
    heal = float(heal_row["elapsed_s"]) - start
    max_t = max(float(row["elapsed_s"]) - start for row in event_rows)
    min_t = min(-1.0, min(float(row["elapsed_s"]) - start for row in event_rows))
    x_max = math.ceil(max_t + 2)
    x_min = math.floor(min_t)
    left_pad = 10 if mobile else 16

    def sx(value: float) -> float:
        return x0 + left_pad + ((value - x_min) / (x_max - x_min)) * (width - left_pad * 2)

    key_rows = [row for row in event_rows if row["event"] not in {"partition-start", "partition-heal"}]
    important = []
    for row in key_rows:
        event = row["event"]
        if experiment == "etcd" or event in {
            "majority-one-write",
            "minority-one-write",
            "majority-one-read",
            "minority-one-read",
            "minority-quorum-write",
            "majority-quorum-read",
            "post-heal-majority-read",
            "post-heal-minority-read",
            "nodetool-repair",
            "final-cap-cassandra1-read",
            "final-cap-cassandra3-read",
        }:
            important.append(row)

    number_by_event = {row["event"]: number_offset + index + 1 for index, row in enumerate(important)}
    positioned: list[tuple[dict[str, str], float, float]] = []
    for row in important:
        t = float(row["elapsed_s"]) - start
        positioned.append((row, t, sx(t)))

    lane_gap = 20 if mobile else 23
    min_x_gap = 18 if mobile else 23
    lane_last_x: list[float] = []
    lane_by_event: dict[str, int] = {}
    for row, _t, x in positioned:
        event = row["event"]
        for lane, last_x in enumerate(lane_last_x):
            if x - last_x >= min_x_gap:
                lane_by_event[event] = lane
                lane_last_x[lane] = x
                break
        else:
            lane_by_event[event] = len(lane_last_x)
            lane_last_x.append(x)

    lane_count = max(1, len(lane_last_x))
    max_lane_offset = (lane_count - 1) * lane_gap / 2
    title_lines = wrap_text(labels[experiment], 48 if mobile else 120)
    header_label_y = y0 + 25 + (len(title_lines) - 1) * 15 + 20
    first_lane_y = header_label_y + 24
    lane_center_y = first_lane_y + max_lane_offset
    last_lane_y = lane_center_y + max_lane_offset
    x_axis_y = last_lane_y + 30
    panel_h = int(x_axis_y + 32 - y0)

    def lane_y(lane: int) -> float:
        return lane_center_y + (lane - (lane_count - 1) / 2) * lane_gap

    parts: list[str] = []
    parts.append(f'<rect x="{x0}" y="{y0}" width="{width}" height="{panel_h}" rx="12" fill="{CARD}" stroke="{GRID}"/>')
    for index, line in enumerate(title_lines):
        parts.append(text(x0 + 14, y0 + 25 + index * 15, line, 12.5 if mobile else 14, 720))

    cut_x = sx(0)
    heal_x = sx(heal)
    parts.append(f'<rect x="{cut_x:.1f}" y="{first_lane_y - 19:.1f}" width="{max(1, heal_x - cut_x):.1f}" height="{last_lane_y - first_lane_y + 38:.1f}" fill="{PARTITION}" opacity="0.72"/>')
    for lane in range(lane_count):
        y = lane_y(lane)
        parts.append(f'<line x1="{sx(x_min):.1f}" y1="{y:.1f}" x2="{sx(x_max):.1f}" y2="{y:.1f}" stroke="{GRID}" stroke-width="1.1"/>')
    parts.append(f'<line x1="{cut_x:.1f}" y1="{first_lane_y - 25:.1f}" x2="{cut_x:.1f}" y2="{last_lane_y + 25:.1f}" stroke="{RED}" stroke-width="2" stroke-dasharray="5 4"/>')
    parts.append(f'<line x1="{heal_x:.1f}" y1="{first_lane_y - 25:.1f}" x2="{heal_x:.1f}" y2="{last_lane_y + 25:.1f}" stroke="{BLUE}" stroke-width="2" stroke-dasharray="5 4"/>')
    parts.append(text(cut_x + 5, header_label_y, labels["partition"], 9.5, 700, RED, "start"))
    parts.append(text(heal_x - 5, header_label_y, labels["heal"], 9.5, 700, BLUE, "end"))

    parts.append(f'<line x1="{sx(x_min):.1f}" y1="{x_axis_y:.1f}" x2="{sx(x_max):.1f}" y2="{x_axis_y:.1f}" stroke="{MUTED}" stroke-width="1.4"/>')
    for tick in range(x_min, x_max + 1):
        if tick % (5 if x_max > 25 else 2) != 0:
            continue
        tx = sx(tick)
        parts.append(f'<line x1="{tx:.1f}" y1="{x_axis_y - 5:.1f}" x2="{tx:.1f}" y2="{x_axis_y + 5:.1f}" stroke="{MUTED}" stroke-width="1"/>')
        parts.append(text(tx, x_axis_y + 19, tick, 9.5, 400, MUTED, "middle"))

    legend_entries: list[str] = []
    radius = 8.8 if mobile else 9.5
    for row, t, x in positioned:
        number = number_by_event[row["event"]]
        color = event_color(row)
        y = lane_y(lane_by_event[row["event"]])
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{color}"/>')
        parts.append(text(x, y + 3.2, number, 8.2, 800, "#ffffff", "middle"))
        label = EVENT_LABELS[lang].get(row["event"], row["event"])
        value = f" → {row['value']}" if row.get("value") else ""
        legend_entries.append(f"{number}. {label}{value} ({t:.1f}s)")

    return parts, y0 + panel_h, legend_entries


def render(rows: list[dict[str, str]], lang: str, mobile: bool, measured_date: str) -> str:
    labels = LABELS[lang]
    width = 390 if mobile else 780
    margin = 20 if mobile else 24
    panel_width = width - margin * 2
    title_lines = wrap_text(labels["title"], 42 if mobile else 100)
    subtitle_lines = wrap_text(labels["subtitle"], 50 if mobile else 106)
    visible_subtitle_lines = subtitle_lines[:3 if mobile else 2]
    subtitle_start = 58 + (len(title_lines) - 1) * 20
    subtitle_bottom = subtitle_start + (len(visible_subtitle_lines) - 1) * 17
    seconds_y = subtitle_bottom + 20
    top = seconds_y + 13
    parts: list[str] = []

    etcd_parts, etcd_bottom, etcd_legend = panel(rows, "etcd", lang, mobile, margin, top, panel_width)
    cassandra_top = etcd_bottom + (18 if mobile else 20)
    cassandra_parts, cassandra_bottom, cassandra_legend = panel(rows, "cassandra", lang, mobile, margin, cassandra_top, panel_width, len(etcd_legend))

    legend_width = 34 if mobile else 74
    legend_entries = etcd_legend + cassandra_legend
    wrapped: list[str] = []
    for entry in legend_entries:
        wrapped.extend(wrap_text(entry, legend_width))
    columns = 1 if mobile else 2
    rows_needed = math.ceil(len(wrapped) / columns)
    legend_line_h = 15 if mobile else 16
    legend_h = rows_needed * legend_line_h + 48 + (18 if mobile else 0)
    footer_h = 58
    height = int(cassandra_bottom + legend_h + footer_h + 8)

    parts.insert(0, f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">')
    parts.insert(1, f'<title id="title">{esc(labels["title"])}</title>')
    parts.insert(2, f'<desc id="desc">{esc(labels["subtitle"])}</desc>')
    parts.insert(3, f'<rect width="{width}" height="{height}" rx="16" fill="#ffffff"/>')
    for index, line in enumerate(title_lines):
        parts.insert(4 + index, text(margin, 35 + index * 20, line, 16.5 if mobile else 20, 780))
    header_insert = 4 + len(title_lines)
    for index, line in enumerate(visible_subtitle_lines):
        parts.insert(header_insert + index, text(margin, subtitle_start + index * 17, line, 11.5 if mobile else 12.5, 400, MUTED))
    insertion_point = header_insert + len(visible_subtitle_lines)
    parts.insert(insertion_point, text(margin, seconds_y, labels["seconds"], 10.5, 500, MUTED))
    parts.extend(etcd_parts)
    parts.extend(cassandra_parts)

    legend_y = cassandra_bottom + 28
    parts.append(text(margin, legend_y, labels["events"], 13 if mobile else 14, 760))
    col_width = panel_width / columns
    for index, line in enumerate(wrapped):
        col = index // rows_needed
        row = index % rows_needed
        x = margin + col * col_width
        y = legend_y + 20 + row * legend_line_h
        parts.append(text(x, y, line, 9.5 if mobile else 10.3, 400, INK))

    swatch_y = legend_y + 24 + rows_needed * legend_line_h
    swatches = [(GREEN, labels["accepted"]), (AMBER, labels["stale"]), (RED, labels["failed"]), (BLUE, labels["repair"])]
    if mobile:
        for index, (color, label) in enumerate(swatches):
            sw_x = margin + (index % 2) * (panel_width / 2)
            sw_y = swatch_y + (index // 2) * 18
            parts.append(f'<circle cx="{sw_x + 5}" cy="{sw_y - 4}" r="5" fill="{color}"/>')
            parts.append(text(sw_x + 15, sw_y, label, 9.8, 400, MUTED))
    else:
        sw_x = margin
        for color, label in swatches:
            parts.append(f'<circle cx="{sw_x + 5}" cy="{swatch_y - 4}" r="5" fill="{color}"/>')
            parts.append(text(sw_x + 15, swatch_y, label, 9.8, 400, MUTED))
            sw_x += 112 + len(label) * 3.7
    footer_lines = wrap_text(labels["footer"].format(date=measured_date), 54 if mobile else 112)
    for index, line in enumerate(footer_lines[:2]):
        parts.append(text(margin, height - 30 + index * 14, line, 9.5 if mobile else 10.2, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=RESULTS)
    args = parser.parse_args()
    rows, measured_date = load_events()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for lang, suffix in [("en", ""), ("es", ".es")]:
        for mobile, mobile_suffix in [(False, ""), (True, "-mobile")]:
            name = f"cap-partition-timeline{mobile_suffix}{suffix}.svg"
            (args.output_dir / name).write_text(render(rows, lang, mobile, measured_date), encoding="utf-8")
            print(f"wrote {args.output_dir / name}")


if __name__ == "__main__":
    main()
