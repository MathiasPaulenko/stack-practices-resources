#!/usr/bin/env python3

"""Generate compact SVG evidence panels for the AssertJ version matrix."""

import json
from pathlib import Path

from generate_behavior_visuals import GRID, GREEN, GREEN_BG, MUTED, RED, RED_BG, badge, fit, svg_open, text

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
EXCEPTION_SCENARIO = "multiple-exception-assertions"


def exception_status(version_result: dict) -> dict:
    return next(row for row in version_result["scenarios"] if row["id"] == EXCEPTION_SCENARIO)


def other_match_count(version_result: dict) -> tuple[int, int]:
    rows = [row for row in version_result["scenarios"] if row["id"] != EXCEPTION_SCENARIO]
    return sum(1 for row in rows if row["matchesCanonicalExpectation"]), len(rows)


def status_labels(row: dict, lang: str) -> tuple[str, str, str]:
    if row["matchesCanonicalExpectation"]:
        return ("2 agregados", GREEN, GREEN_BG) if lang == "es" else ("2 collected", GREEN, GREEN_BG)
    return ("primero hard", RED, RED_BG) if lang == "es" else ("first hard", RED, RED_BG)


def desktop(lang: str, matrix: dict) -> str:
    es = lang == "es"
    title = "Compatibilidad medida entre versiones de AssertJ" if es else "Measured AssertJ version compatibility"
    scenarios = matrix["summary"]["scenariosPerVersion"]
    subtitle = (
        f"{scenarios} escenarios reejecutados contra {matrix['summary']['versions']} versiones de AssertJ; solo cambia la agregación pre-3.24"
        if es else
        f"{scenarios} scenarios rerun against {matrix['summary']['versions']} AssertJ versions; only pre-3.24 exception aggregation changes"
    )
    width, height = 760, 352
    out = svg_open(width, height)
    out += text(28, 42, title, 23, 800)
    out += text(28, 66, fit(subtitle, 105), 13, 400, MUTED)

    label_x = 28
    col_x = [292, 382, 472, 562, 652]
    header_y = 112
    out += text(label_x, header_y, "comportamiento" if es else "behavior", 11, 700, MUTED)
    for x, version in zip(col_x, matrix["harness"]["assertjVersions"]):
        out += text(x + 39, header_y, version, 11, 700, MUTED, "middle")

    rows = [
        ("agregación de excepciones" if es else "exception aggregation", EXCEPTION_SCENARIO),
        (f"otros {scenarios - 1} comportamientos" if es else f"other {scenarios - 1} behaviors", None),
    ]
    y = 145
    for row_index, (label, scenario_id) in enumerate(rows):
        out += f'<line x1="28" y1="{y - 24}" x2="732" y2="{y - 24}" stroke="{GRID}"/>\n'
        out += text(label_x, y + 5, label, 12, 700)
        for x, version_result in zip(col_x, matrix["versions"]):
            if scenario_id:
                row = exception_status(version_result)
                badge_label, color, fill = status_labels(row, lang)
            else:
                matched, total = other_match_count(version_result)
                badge_label = f"{matched}/{total}"
                color, fill = (GREEN, GREEN_BG) if matched == total else (RED, RED_BG)
            out += badge(x, y - 13, badge_label, fill, color, width=78)
        y += 52

    change_y = y + 12
    if es:
        finding = "3.23.1 publica solo la primera excepción ausente; desde 3.24.0 el informe agrega las dos."
    else:
        finding = "3.23.1 publishes only the first missing exception; since 3.24.0 the report aggregates both."
    out += text(28, change_y + 24, fit(finding, 105), 12, 650, RED if es else RED)
    harness = matrix["harness"]
    source = (
        f"Fuente: results/version-matrix.json · JUnit {harness['junitJupiter']}, Surefire {harness['surefire']}, Java {harness['java']}"
        if es else
        f"Source: results/version-matrix.json · JUnit {harness['junitJupiter']}, Surefire {harness['surefire']}, Java {harness['java']}"
    )
    out += text(28, 326, fit(source, 105), 11, 400, MUTED)
    out += "</svg>\n"
    return out


def mobile(lang: str, matrix: dict) -> str:
    es = lang == "es"
    title = "AssertJ por versión" if es else "AssertJ by version"
    scenarios = matrix["summary"]["scenariosPerVersion"]
    width, height = 430, 590
    out = svg_open(width, height)
    out += text(22, 40, title, 22, 800)
    subtitle = (
        f"{scenarios} escenarios × {matrix['summary']['versions']} versiones"
        if es else
        f"{scenarios} scenarios × {matrix['summary']['versions']} versions"
    )
    out += text(22, 64, subtitle, 13, 400, MUTED)

    y = 92
    for version_result in matrix["versions"]:
        row = exception_status(version_result)
        badge_label, color, fill = status_labels(row, lang)
        matched, total = other_match_count(version_result)
        out += f'<rect x="22" y="{y}" width="386" height="76" rx="10" fill="#f8fafc" stroke="{GRID}"/>\n'
        out += text(34, y + 23, f"AssertJ {version_result['version']}", 13, 800)
        out += badge(292, y + 10, badge_label, fill, color, width=100)
        exception_label = "agregación de excepciones" if es else "exception aggregation"
        out += text(34, y + 43, exception_label, 10, 500, MUTED)
        other_label = (
            f"otros comportamientos: {matched}/{total} coinciden"
            if es else
            f"other behaviors: {matched}/{total} match"
        )
        out += text(34, y + 63, other_label, 10, 650, GREEN if matched == total else RED)
        y += 86

    if es:
        finding = "3.23.1 publica solo la primera excepción ausente."
    else:
        finding = "3.23.1 publishes only the first missing exception."
    out += text(22, y + 18, fit(finding, 55), 11, 650, RED)
    harness = matrix["harness"]
    source = (
        f"Fuente: version-matrix.json · JUnit {harness['junitJupiter']}, Java {harness['java']}"
        if es else
        f"Source: version-matrix.json · JUnit {harness['junitJupiter']}, Java {harness['java']}"
    )
    out += text(22, y + 42, fit(source, 58), 10, 400, MUTED)
    out += "</svg>\n"
    return out


def main() -> None:
    matrix = json.loads((RESULTS / "version-matrix.json").read_text(encoding="utf-8"))
    outputs = {
        "soft-assertions-version-matrix.svg": desktop("en", matrix),
        "soft-assertions-version-matrix.es.svg": desktop("es", matrix),
        "soft-assertions-version-matrix-mobile.svg": mobile("en", matrix),
        "soft-assertions-version-matrix-mobile.es.svg": mobile("es", matrix),
    }
    for name, content in outputs.items():
        (RESULTS / name).write_text(content, encoding="utf-8")
    print(f"wrote {len(outputs)} version SVG files")


if __name__ == "__main__":
    main()
