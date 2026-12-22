#!/usr/bin/env python3
"""Render measured concurrent-runner intervals from race-events.csv."""

from __future__ import annotations

import csv
import html
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
ASSETS = ROOT / "assets"

TOOLS = ["flyway", "alembic", "liquibase", "sequelize"]
TOOL_LABELS = {
    "en": {
        "flyway": "Flyway",
        "alembic": "Alembic",
        "liquibase": "Liquibase initialized",
        "sequelize": "Sequelize",
    },
    "es": {
        "flyway": "Flyway",
        "alembic": "Alembic",
        "liquibase": "Liquibase inicializado",
        "sequelize": "Sequelize",
    },
}
INK = "#0f172a"
MUTED = "#64748b"
GRID = "#dbe4ef"
BG = "#ffffff"
GOOD = "#22c55e"
BAD = "#ef4444"
WAIT = "#f59e0b"


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def load_events() -> dict[tuple[str, str], dict[str, dict[str, float]]]:
    data: dict[tuple[str, str], dict[str, dict[str, float]]] = {}
    with (RESULTS / "race-events.csv").open(encoding="utf-8", newline="") as fh:
        for row in csv.DictReader(fh):
            key = (row["tool"], row["mode"])
            data.setdefault(key, {})
            t = float(row["t"])
            event = row["event"]
            if event == "runner A started":
                data[key].setdefault("A", {})["start"] = t
            elif event == "runner B started":
                data[key].setdefault("B", {})["start"] = t
            elif event.startswith("runner A exited"):
                data[key].setdefault("A", {})["end"] = t
                data[key]["A"]["exit"] = float(event.rsplit(" ", 1)[1])
            elif event.startswith("runner B exited"):
                data[key].setdefault("B", {})["end"] = t
                data[key]["B"]["exit"] = float(event.rsplit(" ", 1)[1])
    return data


def load_signals() -> dict[str, str]:
    rows = json.loads((RESULTS / "matrix.json").read_text(encoding="utf-8"))
    return {row["tool"]: row["signal"] for row in rows if row["scenario"] == "concurrent deploy race"}


def choose(data: dict[tuple[str, str], dict[str, dict[str, float]]], tool: str) -> dict[str, dict[str, float]]:
    mode = "warm" if tool in {"liquibase", "sequelize"} and (tool, "warm") in data else "cold"
    return data[(tool, mode)]


def signal_note(signal: str, lang: str = "en") -> str:
    notes = {
        "en": {
            "waits then no-op": "lock wait → no-op",
            "cold-init race failure": "metadata race → exit 1",
            "no lock; duplicate history": "both execute → exit 1",
            "conditional": "lock wait → no-op",
        },
        "es": {
            "waits then no-op": "espera el lock → no-op",
            "cold-init race failure": "carrera de metadata → exit 1",
            "no lock; duplicate history": "ambos ejecutan → exit 1",
            "conditional": "espera el lock → no-op",
        },
    }
    return notes[lang].get(signal, signal)


def render(width: int, mobile: bool = False, lang: str = "en") -> str:
    events = load_events()
    signals = load_signals()
    runs = {tool: choose(events, tool) for tool in TOOLS}
    max_t = max(interval.get("end", 0) for run in runs.values() for interval in run.values())
    axis_max = max(6, math.ceil(max_t + 0.5))

    if mobile:
        left, right = 60, 70
        panel_h = 122
        top = 92
        bottom = 74
    else:
        left, right = 180, 180
        panel_h = 82
        top = 82
        bottom = 58
    height = top + panel_h * len(TOOLS) + bottom
    plot_w = width - left - right

    def x(t: float) -> float:
        return left + (t / axis_max) * plot_w

    if lang == "es":
        title = "Carrera de migraciones medida" if mobile else "Runners de migración concurrentes: solape medido"
        desc = "Los intervalos son tiempos medidos de arranque y salida de proceso en race-events.csv. La migración duerme cuatro segundos para exponer el comportamiento de locks."
        subtitle_mobile_1 = "Dos runners atacan una base. A arranca en 0s, B en 0.1s."
        subtitle_mobile_2 = "Cuerpo de la migración: SELECT pg_sleep(4)."
        subtitle_desktop = "Dos runners atacan la misma base. A arranca en 0s, B en 0.1s; cuerpo de la migración: SELECT pg_sleep(4)."
    else:
        title = "Migration race: measured overlap" if mobile else "Concurrent migration runners: measured overlap"
        desc = "Intervals are measured process start and exit times from race-events.csv. The migration body sleeps for four seconds to expose locking behavior."
        subtitle_mobile_1 = "Two runners hit one database. A starts at 0s, B at 0.1s."
        subtitle_mobile_2 = "Migration body: SELECT pg_sleep(4)."
        subtitle_desktop = "Two runners hit the same database. A starts at 0s, B at 0.1s; migration body: SELECT pg_sleep(4)."
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(title)}</title>',
        f'<desc id="desc">{esc(desc)}</desc>',
        f'<rect width="{width}" height="{height}" fill="{BG}"/>',
        f'<text x="24" y="31" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="20" font-weight="700" fill="{INK}">{esc(title)}</text>',
    ]
    if mobile:
        out.extend(
            [
                f'<text x="24" y="55" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="12.5" fill="{MUTED}">{esc(subtitle_mobile_1)}</text>',
                f'<text x="24" y="74" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="12.5" fill="{MUTED}">{esc(subtitle_mobile_2)}</text>',
            ]
        )
    else:
        out.append(f'<text x="24" y="55" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="12.5" fill="{MUTED}">{esc(subtitle_desktop)}</text>')

    for tick in range(0, axis_max + 1, 2):
        tx = x(tick)
        out.append(f'<line x1="{tx:.1f}" y1="{top - 12}" x2="{tx:.1f}" y2="{height - bottom + 8}" stroke="{GRID}" stroke-width="1"/>')
        out.append(f'<text x="{tx:.1f}" y="{height - bottom + 28}" text-anchor="middle" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="11" fill="{MUTED}">{tick}s</text>')

    for idx, tool in enumerate(TOOLS):
        y = top + idx * panel_h
        if idx % 2 == 0:
            card_y = y - 10 if mobile else y - 16
            card_h = panel_h - 10 if mobile else panel_h - 4
            out.append(f'<rect x="12" y="{card_y}" width="{width - 24}" height="{card_h}" rx="10" fill="#f8fafc"/>')
        tool_y = y + 8 if mobile else y + 20
        out.append(f'<text x="24" y="{tool_y}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="14" font-weight="750" fill="{INK}">{esc(TOOL_LABELS[lang][tool])}</text>')
        run = runs[tool]
        lane_y = {"A": y + 32, "B": y + 63} if mobile else {"A": y + 4, "B": y + 35}
        for lane in ["A", "B"]:
            interval = run.get(lane, {})
            start = interval.get("start", 0.0)
            end = interval.get("end", start)
            exit_code = int(interval.get("exit", 0))
            color = GOOD if exit_code == 0 else BAD
            ly = lane_y[lane]
            label_x = 24 if mobile else 100
            out.append(f'<text x="{label_x}" y="{ly + 14}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="11" fill="{MUTED}">{lane}</text>')
            out.append(f'<rect x="{x(start):.1f}" y="{ly}" width="{max(3, x(end) - x(start)):.1f}" height="18" rx="5" fill="{color}" opacity="0.86"/>')
            out.append(f'<text x="{x(end) + 5:.1f}" y="{ly + 13}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="10.5" fill="{INK}">{end:.1f}s · exit {exit_code}</text>')
        note = signal_note(signals.get(tool, ""), lang)
        if mobile:
            out.append(f'<text x="60" y="{y + 99}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="11.5" font-weight="700" fill="{INK}">{esc(note)}</text>')
        else:
            out.append(f'<text x="{width - right + 20}" y="{y + 31}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="12" font-weight="700" fill="{INK}">{esc(note)}</text>')

    if lang == "es":
        foot_mobile_1 = "Liquibase usa aquí su corrida con base inicializada."
        foot_mobile_2 = "Pruebas frías: results/liquibase-bootstrap-race.csv."
        foot = "Liquibase usa la corrida con base inicializada; las pruebas frías sincronizadas están en results/liquibase-bootstrap-race.csv."
    else:
        foot_mobile_1 = "Liquibase uses its initialized-database run here."
        foot_mobile_2 = "Cold-bootstrap trials: results/liquibase-bootstrap-race.csv."
        foot = "Liquibase uses the initialized-database run here; synchronized cold-bootstrap trials live in results/liquibase-bootstrap-race.csv."
    if mobile:
        out.append(f'<text x="24" y="{height - 32}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="11.5" fill="{MUTED}">{esc(foot_mobile_1)}</text>')
        out.append(f'<text x="24" y="{height - 13}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="11.5" fill="{MUTED}">{esc(foot_mobile_2)}</text>')
    else:
        out.append(f'<text x="24" y="{height - 14}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="11.5" fill="{MUTED}">{esc(foot)}</text>')
    out.append('</svg>')
    return "\n".join(out) + "\n"


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    for lang in ["en", "es"]:
        suffix = "" if lang == "en" else ".es"
        (ASSETS / f"migration-race-timeline{suffix}.svg").write_text(render(1120, lang=lang), encoding="utf-8", newline="\n")
        (ASSETS / f"migration-race-timeline-mobile{suffix}.svg").write_text(render(430, mobile=True, lang=lang), encoding="utf-8", newline="\n")
    print("rendered migration-race-timeline SVGs in English and Spanish")


if __name__ == "__main__":
    main()
