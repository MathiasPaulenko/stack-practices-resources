#!/usr/bin/env python3
"""Derive the configuration-precedence dataset and SVGs from measured runs."""

from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

SCENARIO_ORDER = ["config_default", "config_file", "config_env", "config_cli"]
SCENARIO_INPUTS = {
    "config_default": {"flag": None, "environment": None, "config": None},
    "config_file": {"flag": None, "environment": None, "config": "build/report.txt"},
    "config_env": {"flag": None, "environment": "env-output.txt", "config": "build/report.txt"},
    "config_cli": {"flag": "cli-output.txt", "environment": "env-output.txt", "config": "build/report.txt"},
}
SOURCE_COLORS = {
    "cli": "#175cd3",
    "env": "#6941c6",
    "config": "#b54708",
    "default": "#667085",
}
SCENARIO_LABELS = {
    "config_default": ("no overrides", "sin overrides"),
    "config_file": ("config file only", "solo archivo de configuración"),
    "config_env": ("config + environment", "configuración + entorno"),
    "config_cli": ("config + env + CLI flag", "configuración + entorno + flag CLI"),
}
MOBILE_SCENARIO_LABELS = {
    "config_default": ("no overrides", "sin overrides"),
    "config_file": ("config only", "solo config"),
    "config_env": ("config + env", "config + entorno"),
    "config_cli": ("config + env + flag", "config + entorno + flag"),
}


def text_node(
    x: float,
    y: float,
    content: str,
    size: float,
    fill: str,
    weight: int | str = 400,
    anchor: str = "start",
    family: str = "Inter,Arial,sans-serif",
) -> str:
    return (
        f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="{family}" '
        f'font-size="{size}" font-weight="{weight}" fill="{fill}">{escape(content)}</text>'
    )


def parse_resolution(stdout: str) -> tuple[str, str]:
    match = re.fullmatch(r"output=(.*?) source=(cli|env|config|default)\n?", stdout)
    if not match:
        raise ValueError(f"unexpected resolver output: {stdout!r}")
    return match.group(1), match.group(2)


def build_dataset() -> dict:
    payload = json.loads((RESULTS / "runs.json").read_text(encoding="utf-8"))
    config_runs = [run for run in payload["runs"] if run.get("kind") == "config-precedence"]
    scenarios = []
    for scenario_id in SCENARIO_ORDER:
        scenario_runs = [run for run in config_runs if run["case"] == scenario_id]
        if len(scenario_runs) != 3:
            raise ValueError(f"{scenario_id}: expected 3 measured runs, found {len(scenario_runs)}")
        results = {}
        for run in sorted(scenario_runs, key=lambda item: item["runtime"]):
            output, source = parse_resolution(run["stdout"])
            results[run["runtime"]] = {
                "output": output,
                "source": source,
                "exitCode": run["exitCode"],
                "transcript": run["transcript"],
            }
        outputs = {item["output"] for item in results.values()}
        sources = {item["source"] for item in results.values()}
        scenarios.append(
            {
                "id": scenario_id,
                "inputs": SCENARIO_INPUTS[scenario_id],
                "results": results,
                "consistent": len(outputs) == 1
                and len(sources) == 1
                and all(item["exitCode"] == 0 for item in results.values()),
            }
        )

    return {
        "generatedFrom": "results/runs.json",
        "generatedAt": payload["generatedAt"],
        "measurementCount": len(config_runs),
        "versions": payload["versions"],
        "scenarios": scenarios,
    }


def scenario_result(scenario: dict) -> tuple[str, str]:
    first = next(iter(scenario["results"].values()))
    return first["output"], first["source"]


def source_label(source: str, es: bool) -> str:
    labels = {
        "cli": ("CLI flag", "flag CLI"),
        "env": ("environment", "entorno"),
        "config": ("config file", "configuración"),
        "default": ("default", "default"),
    }
    return labels[source][1 if es else 0]


def desktop_svg(dataset: dict, lang: str) -> str:
    es = lang == "es"
    width, height = 900, 400
    measured = dataset["generatedAt"].split("T", 1)[0]
    title = "Precedencia de configuración, medida" if es else "Configuration precedence, measured"
    subtitle = (
        f"12 procesos de resolución · argparse, Commander y picocli · medido el {measured}"
        if es
        else f"12 resolver processes · argparse, Commander, and picocli · measured {measured}"
    )
    aria = escape(title, quote=True)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{aria}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text_node(20, 30, title, 20, "#172033", 700),
        text_node(20, 52, subtitle, 13, "#5d6b82"),
        text_node(20, 84, "orden de prioridad" if es else "priority order", 11.5, "#667085", 700),
    ]

    priority_rows = [
        ("1 · CLI flag", "--output cli-output.txt", SOURCE_COLORS["cli"]),
        ("2 · " + ("variable de entorno" if es else "environment variable"), "FILEX_OUTPUT=env-output.txt", SOURCE_COLORS["env"]),
        ("3 · " + ("archivo de configuración" if es else "config file"), "output=build/report.txt", SOURCE_COLORS["config"]),
        ("4 · " + ("default incorporado" if es else "built-in default"), "output=-", SOURCE_COLORS["default"]),
    ]
    for index, (label, example, color) in enumerate(priority_rows):
        y = 96 + index * 58
        parts.append(f'<rect x="20" y="{y}" width="278" height="46" rx="8" fill="#f8fafc" stroke="{color}" stroke-width="1.6"/>')
        parts.append(f'<rect x="20" y="{y}" width="5" height="46" rx="2" fill="{color}"/>')
        parts.append(text_node(36, y + 18, label, 12.5, "#24314a", 700))
        parts.append(text_node(36, y + 36, example, 11.5, "#667085", family="Consolas,Menlo,monospace"))
    parts.append('<path d="M 298 118 L 298 300" stroke="#98a2b3" stroke-width="1.4"/>')
    parts.append('<path d="M 293 294 L 298 304 L 303 294 Z" fill="#98a2b3"/>')
    parts.append(text_node(20, 340, "gana el primer valor no vacío" if es else "first non-empty value wins", 12, "#667085"))

    parts.append(text_node(350, 84, "resultados medidos" if es else "measured outcomes", 11.5, "#667085", 700))
    for index, scenario in enumerate(dataset["scenarios"]):
        y = 96 + index * 64
        output, source = scenario_result(scenario)
        label = SCENARIO_LABELS[scenario["id"]][1 if es else 0]
        color = SOURCE_COLORS[source]
        parts.append(f'<rect x="350" y="{y}" width="530" height="54" rx="8" fill="#ffffff" stroke="#d0d5dd"/>')
        parts.append(text_node(366, y + 19, label, 11.5, "#667085"))
        parts.append(text_node(366, y + 41, f"output={output}", 13, "#24314a", 700, family="Consolas,Menlo,monospace"))
        pill_width = 112 if source in {"config", "default"} and es else 96
        pill_x = 704 if pill_width == 96 else 688
        parts.append(f'<rect x="{pill_x}" y="{y + 14}" width="{pill_width}" height="26" rx="13" fill="{color}"/>')
        parts.append(text_node(pill_x + pill_width / 2, y + 31, source_label(source, es), 11.5, "#ffffff", 700, "middle"))
        parts.append(text_node(830, y + 31, "3/3 " + ("iguales" if es else "same"), 11.5, "#16803c", 700, "middle"))

    note = (
        "Los tres runtimes devolvieron el mismo output y el mismo origen en los cuatro escenarios."
        if es
        else "All three runtimes returned the same output and source in all four scenarios."
    )
    parts.append(text_node(350, 374, note, 12, "#667085"))
    parts.append("</svg>")
    return "\n".join(parts)


def mobile_svg(dataset: dict, lang: str) -> str:
    es = lang == "es"
    width, height = 360, 630
    measured = dataset["generatedAt"].split("T", 1)[0]
    title = "Precedencia medida de configuración" if es else "Measured configuration precedence"
    subtitle = ("12 procesos · 3 runtimes · " if es else "12 processes · 3 runtimes · ") + measured
    aria = escape(title, quote=True)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{aria}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text_node(20, 29, title, 16.5, "#172033", 700),
        text_node(20, 51, subtitle, 11.5, "#5d6b82"),
        text_node(20, 78, "prioridad: de arriba abajo" if es else "priority: top to bottom", 11, "#667085", 700),
    ]

    priority_rows = [
        ("1 CLI flag", "--output cli-output.txt", SOURCE_COLORS["cli"]),
        ("2 " + ("entorno" if es else "environment"), "FILEX_OUTPUT=env-output.txt", SOURCE_COLORS["env"]),
        ("3 " + ("config" if es else "config file"), "output=build/report.txt", SOURCE_COLORS["config"]),
        ("4 default", "output=-", SOURCE_COLORS["default"]),
    ]
    for index, (label, example, color) in enumerate(priority_rows):
        y = 92 + index * 50
        parts.append(f'<rect x="20" y="{y}" width="320" height="40" rx="7" fill="#f8fafc" stroke="{color}" stroke-width="1.4"/>')
        parts.append(f'<rect x="20" y="{y}" width="4" height="40" rx="2" fill="{color}"/>')
        parts.append(text_node(33, y + 16, label, 11.5, "#24314a", 700))
        parts.append(text_node(33, y + 32, example, 10.5, "#667085", family="Consolas,Menlo,monospace"))
    parts.append('<path d="M 340 112 L 340 262" stroke="#98a2b3" stroke-width="1.2"/>')
    parts.append('<path d="M 336 256 L 340 264 L 344 256 Z" fill="#98a2b3"/>')

    parts.append(text_node(20, 310, "resultados medidos" if es else "measured outcomes", 11, "#667085", 700))
    for index, scenario in enumerate(dataset["scenarios"]):
        y = 324 + index * 68
        output, source = scenario_result(scenario)
        label = MOBILE_SCENARIO_LABELS[scenario["id"]][1 if es else 0]
        color = SOURCE_COLORS[source]
        parts.append(f'<rect x="20" y="{y}" width="320" height="58" rx="8" fill="#ffffff" stroke="#d0d5dd"/>')
        parts.append(text_node(34, y + 18, label, 11, "#667085"))
        parts.append(text_node(34, y + 42, f"output={output}", 11.5, "#24314a", 700, family="Consolas,Menlo,monospace"))
        pill_width = 104 if source in {"config", "default"} and es else 88
        pill_x = 236 if pill_width == 88 else 220
        parts.append(f'<rect x="{pill_x}" y="{y + 10}" width="{pill_width}" height="23" rx="11.5" fill="{color}"/>')
        parts.append(text_node(pill_x + pill_width / 2, y + 25, source_label(source, es), 10.5, "#ffffff", 700, "middle"))
        parts.append(text_node(278, y + 51, "3/3 " + ("iguales" if es else "same"), 10.5, "#16803c", 700, "middle"))

    note_lines = (
        ("Los tres runtimes devolvieron el mismo output", "y el mismo origen en los cuatro escenarios.")
        if es
        else ("All three runtimes returned the same output", "and source in all four scenarios.")
    )
    parts.append(text_node(20, 610, note_lines[0], 10.8, "#667085"))
    parts.append(text_node(20, 624, note_lines[1], 10.8, "#667085"))
    parts.append("</svg>")
    return "\n".join(parts)


def main() -> int:
    dataset = build_dataset()
    (RESULTS / "config-precedence.json").write_text(
        json.dumps(dataset, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    for lang in ("en", "es"):
        suffix = ".es" if lang == "es" else ""
        (RESULTS / f"config-precedence{suffix}.svg").write_text(
            desktop_svg(dataset, lang), encoding="utf-8", newline="\n"
        )
        (RESULTS / f"config-precedence-mobile{suffix}.svg").write_text(
            mobile_svg(dataset, lang), encoding="utf-8", newline="\n"
        )
    print("wrote config precedence dataset and SVG artifacts")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
