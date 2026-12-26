#!/usr/bin/env python3
"""Render the measured GitHub Actions shard/gate timeline as bilingual SVGs."""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "evidence" / "github-actions-python-gate-jobs.json"
OUT = ROOT / "figures"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
PANEL = "#f7f9fc"
BLUE = "#2563eb"
TEAL = "#0f766e"
GREEN = "#15803d"
GRAY = "#8a94a6"
AMBER = "#b45309"
FONT = "Inter, Arial, sans-serif"
MONO = "Consolas, Courier New, monospace"


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def text(
    x: float,
    y: float,
    value: object,
    size: float = 12,
    weight: int = 400,
    fill: str = INK,
    anchor: str = "start",
    family: str = FONT,
) -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def line(x1: float, y1: float, x2: float, y2: float, stroke: str = GRID, width: float = 1, dash: str | None = None) -> str:
    dash_attr = f' stroke-dasharray="{dash}"' if dash else ""
    return (
        f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
        f'stroke="{stroke}" stroke-width="{width}"{dash_attr}/>'
    )


def rect(x: float, y: float, width: float, height: float, fill: str, rx: float = 6, stroke: str | None = None) -> str:
    stroke_attr = f' stroke="{stroke}"' if stroke else ""
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height}" rx="{rx}" fill="{fill}"{stroke_attr}/>'


def header(width: int, height: int, title: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<title>{esc(title)}</title>',
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
    ]


def parse_ts(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def strings(lang: str) -> dict[str, str]:
    if lang == "es":
        return {
            "title": "Corrida CI real: shards en paralelo, gate downstream",
            "title_mobile_1": "Corrida CI real:",
            "title_mobile_2": "shards en paralelo, gate downstream",
            "subtitle": "GitHub Actions run 51874910796 · tiempos UTC del 2026-12-26",
            "subtitle_mobile": "Run 51874910796 · tiempos UTC",
            "queue": "cola + runner",
            "queue_sub": "run creado antes de los jobs",
            "standard_sub": "sube .coverage.standard",
            "express_sub": "sube .coverage.express",
            "gate": "merge + gate",
            "gate_sub": "combine, report y XML",
            "seconds": "segundos desde la creación del run",
            "overlap": "12 s de solape real entre shards",
            "gap": "el gate espera a ambos shards",
            "source": "Fuente: evidence/github-actions-python-gate-jobs.json · medido 2026-12-26",
            "source_mobile": "Fuente: github-actions-python-gate-jobs.json",
            "duration": "s",
        }
    return {
        "title": "Real CI run: parallel shards, one downstream gate",
        "title_mobile_1": "Real CI run:",
        "title_mobile_2": "parallel shards, one downstream gate",
        "subtitle": "GitHub Actions run 51874910796 · UTC times from 2026-12-26",
        "subtitle_mobile": "Run 51874910796 · UTC times",
        "queue": "queue + runner",
        "queue_sub": "run created before jobs start",
        "standard_sub": "uploads .coverage.standard",
        "express_sub": "uploads .coverage.express",
        "gate": "merge + gate",
        "gate_sub": "combine, report, and XML",
        "seconds": "seconds since run creation",
        "overlap": "12 s of real shard overlap",
        "gap": "the gate waits for both shards",
        "source": "Source: evidence/github-actions-python-gate-jobs.json · measured 2026-12-26",
        "source_mobile": "Source: github-actions-python-gate-jobs.json",
        "duration": "s",
    }


def load_data() -> dict:
    data = json.loads(DATA.read_text(encoding="utf-8"))
    run_start = parse_ts(data["run"]["createdAt"])
    run_end = parse_ts(data["run"]["updatedAt"])
    rows = [
        {
            "key": "queue",
            "start": 0.0,
            "end": min((parse_ts(job["startedAt"]) - run_start).total_seconds() for job in data["jobs"]),
            "color": GRAY,
        }
    ]
    colors = {"Python shard (standard)": BLUE, "Python shard (express)": TEAL, "Merge raw data and enforce gate": GREEN}
    for job in data["jobs"]:
        rows.append(
            {
                "key": job["name"],
                "start": (parse_ts(job["startedAt"]) - run_start).total_seconds(),
                "end": (parse_ts(job["completedAt"]) - run_start).total_seconds(),
                "color": colors[job["name"]],
            }
        )
    return {"data": data, "rows": rows, "total": (run_end - run_start).total_seconds()}


def scale_factory(x0: float, width: float, total: float):
    def scale(seconds: float) -> float:
        return x0 + seconds / total * width

    return scale


def axis(parts: list[str], scale, x0: float, width: float, y: float, total: float, lang: str, mobile: bool) -> None:
    ticks = [0, 10, 20, 30, int(total)]
    parts.append(line(x0, y, x0 + width, y, GRID, 1))
    for tick in ticks:
        x = scale(tick)
        parts.append(line(x, y, x, y + 5, GRID, 1))
        parts.append(text(x, y + (18 if not mobile else 16), str(tick), 9 if not mobile else 9.2, 400, MUTED, "middle", MONO))
    parts.append(text(x0 + width, y + (33 if not mobile else 31), strings(lang)["seconds"], 9.5 if not mobile else 9.2, 400, MUTED, "end"))


def duration_label(seconds: float, lang: str) -> str:
    return f"{int(seconds)} {strings(lang)['duration']}"


def render_desktop(data: dict, lang: str) -> str:
    s = strings(lang)
    width, height = 760, 350
    parts = header(width, height, s["title"])
    parts.extend(
        [
            text(28, 34, s["title"], 19, 800),
            text(28, 56, s["subtitle"], 11.5, 400, MUTED),
        ]
    )

    x0, timeline_w = 225, 490
    scale = scale_factory(x0, timeline_w, data["total"])
    rows = [
        ("queue", s["queue"], s["queue_sub"], 91),
        ("Python shard (standard)", "Python shard (standard)", s["standard_sub"], 139),
        ("Python shard (express)", "Python shard (express)", s["express_sub"], 187),
        ("Merge raw data and enforce gate", s["gate"], s["gate_sub"], 259),
    ]
    by_key = {row["key"]: row for row in data["rows"]}

    both_done = max(by_key["Python shard (standard)"]["end"], by_key["Python shard (express)"]["end"])
    gate_start = by_key["Merge raw data and enforce gate"]["start"]
    parts.append(line(scale(both_done), 116, scale(both_done), 246, AMBER, 1.2, "4 4"))
    parts.append(line(scale(gate_start), 116, scale(gate_start), 246, AMBER, 1.2, "4 4"))

    for key, label, subtitle, y in rows:
        row = by_key[key]
        start_x, end_x = scale(row["start"]), scale(row["end"])
        outside = end_x + 62 < x0 + timeline_w
        parts.append(text(28, y + 13, label, 11.5, 750))
        parts.append(text(28, y + 31, subtitle, 9.5, 400, MUTED))
        parts.append(rect(x0, y, timeline_w, 25, PANEL, 7, GRID))
        parts.append(rect(start_x, y, end_x - start_x, 25, row["color"], 7))
        parts.append(text(end_x + 8 if outside else end_x - 8, y + 17, duration_label(row["end"] - row["start"], lang), 10, 750, INK if outside else "#ffffff", "start" if outside else "end", MONO))

    overlap_start = max(by_key["Python shard (standard)"]["start"], by_key["Python shard (express)"]["start"])
    overlap_end = min(by_key["Python shard (standard)"]["end"], by_key["Python shard (express)"]["end"])
    overlap_x0, overlap_x1 = scale(overlap_start), scale(overlap_end)
    parts.append(line(overlap_x0, 222, overlap_x1, 222, BLUE, 2))
    parts.append(line(overlap_x0, 217, overlap_x0, 227, BLUE, 2))
    parts.append(line(overlap_x1, 217, overlap_x1, 227, BLUE, 2))
    parts.append(text((overlap_x0 + overlap_x1) / 2, 239, s["overlap"], 10, 700, BLUE, "middle"))
    parts.append(text((scale(both_done) + scale(gate_start)) / 2, 252, s["gap"], 9.5, 700, AMBER, "middle"))

    axis(parts, scale, x0, timeline_w, 304, data["total"], lang, False)
    parts.append(text(28, 338, s["source"], 9.5, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_mobile(data: dict, lang: str) -> str:
    s = strings(lang)
    width, height = 360, 520
    parts = header(width, height, s["title_mobile_1"] + " " + s["title_mobile_2"])
    parts.extend(
        [
            text(22, 32, s["title_mobile_1"], 15.5, 800),
            text(22, 53, s["title_mobile_2"], 15.5, 800),
            text(22, 74, s["subtitle_mobile"], 10, 400, MUTED),
        ]
    )

    x0, timeline_w = 26, 304
    scale = scale_factory(x0, timeline_w, data["total"])
    rows = [
        ("queue", s["queue"], s["queue_sub"], 112),
        ("Python shard (standard)", "Python shard (standard)", s["standard_sub"], 194),
        ("Python shard (express)", "Python shard (express)", s["express_sub"], 276),
        ("Merge raw data and enforce gate", s["gate"], s["gate_sub"], 386),
    ]
    by_key = {row["key"]: row for row in data["rows"]}

    for key, label, subtitle, y in rows:
        row = by_key[key]
        start_x, end_x = scale(row["start"]), scale(row["end"])
        parts.append(text(26, y, label, 11, 750))
        parts.append(text(26, y + 16, subtitle, 9, 400, MUTED))
        parts.append(text(330, y + 16, duration_label(row["end"] - row["start"], lang), 9.5, 750, INK, "end", MONO))
        parts.append(rect(x0, y + 25, timeline_w, 24, PANEL, 7, GRID))
        parts.append(rect(start_x, y + 25, end_x - start_x, 24, row["color"], 7))

    overlap_start = max(by_key["Python shard (standard)"]["start"], by_key["Python shard (express)"]["start"])
    overlap_end = min(by_key["Python shard (standard)"]["end"], by_key["Python shard (express)"]["end"])
    overlap_x0, overlap_x1 = scale(overlap_start), scale(overlap_end)
    parts.append(line(overlap_x0, 342, overlap_x1, 342, BLUE, 2))
    parts.append(line(overlap_x0, 337, overlap_x0, 347, BLUE, 2))
    parts.append(line(overlap_x1, 337, overlap_x1, 347, BLUE, 2))
    parts.append(text((overlap_x0 + overlap_x1) / 2, 363, s["overlap"], 10, 700, BLUE, "middle"))

    both_done = max(by_key["Python shard (standard)"]["end"], by_key["Python shard (express)"]["end"])
    gate_start = by_key["Merge raw data and enforce gate"]["start"]
    parts.append(line(scale(both_done), 360, scale(both_done), 372, AMBER, 1.2, "3 3"))
    parts.append(line(scale(gate_start), 360, scale(gate_start), 372, AMBER, 1.2, "3 3"))
    parts.append(text(180, 379, s["gap"], 9.8, 700, AMBER, "middle"))

    axis(parts, scale, x0, timeline_w, 466, data["total"], lang, True)
    parts.append(text(22, 506, s["source_mobile"], 9.2, 400, MUTED))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> None:
    OUT.mkdir(exist_ok=True)
    data = load_data()
    outputs = {
        "measure-test-coverage-ci-timeline.svg": render_desktop(data, "en"),
        "measure-test-coverage-ci-timeline.es.svg": render_desktop(data, "es"),
        "measure-test-coverage-ci-timeline-mobile.svg": render_mobile(data, "en"),
        "measure-test-coverage-ci-timeline-mobile.es.svg": render_mobile(data, "es"),
    }
    for name, content in outputs.items():
        (OUT / name).write_text(content, encoding="utf-8", newline="\n")
    print("rendered CI timeline SVGs")


if __name__ == "__main__":
    main()
