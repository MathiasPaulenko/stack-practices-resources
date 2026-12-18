#!/usr/bin/env python3
"""Generate desktop and mobile SVG panels from the soft-assertion behavior matrix."""

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"

TEXT = "#172033"
MUTED = "#5d6b82"
GRID = "#d8e0ea"
BG = "#ffffff"
GREEN = "#15803d"
GREEN_BG = "#dcfce7"
RED = "#dc2626"
RED_BG = "#fee2e2"
AMBER = "#b45309"
AMBER_BG = "#fef3c7"
BLUE = "#1d4ed8"

TRAPS = {
    "en": {
        "missing-assert-all": "no assertAll() → silent pass",
        "manual-assert-all": "all failures in one report",
        "assert-softly-failure": "lambda finalizes the collector",
        "hard-assertion-inside-lambda": "hard failure hides the soft report",
        "unproxied-custom-assertion": "static custom stays hard",
        "proxied-custom-assertion": "proxy joins the collector",
        "mixed-collectors": "first assertAll() wins",
        "extension-shared-collector": "both injections share one report",
        "parameterized-collector": "collector per invocation",
        "parameterized-wrong-order": "indexed arguments go first",
        "expected-exception-softly": "exception checks collect",
        "multiple-exception-assertions": "fixed regression stays fixed",
        "unexpected-exception-inside-lambda": "production exception escapes",
        "auto-closeable": "close() finalizes",
        "hamcrest-condition": "matcher joins as a condition",
        "hamcrest-overload-absent": "no direct matcher overload",
        "recursive-comparison": "field diff stays in collector",
        "generated-entry-point": "generated + standard share collector",
        "bdd-extension": "BDD injection passes",
    },
    "es": {
        "missing-assert-all": "sin assertAll() → pasa en silencio",
        "manual-assert-all": "todos los fallos en un informe",
        "assert-softly-failure": "la lambda cierra el collector",
        "hard-assertion-inside-lambda": "el fallo hard oculta el informe soft",
        "unproxied-custom-assertion": "la custom estática sigue siendo hard",
        "proxied-custom-assertion": "el proxy entra en el collector",
        "mixed-collectors": "gana el primer assertAll()",
        "extension-shared-collector": "ambas inyecciones comparten informe",
        "parameterized-collector": "collector por invocación",
        "parameterized-wrong-order": "primero los argumentos indexados",
        "expected-exception-softly": "excepciones esperadas se agregan",
        "multiple-exception-assertions": "la regresión corregida sigue verde",
        "unexpected-exception-inside-lambda": "la excepción de producción escapa",
        "auto-closeable": "close() finaliza",
        "hamcrest-condition": "el matcher entra como condición",
        "hamcrest-overload-absent": "no existe overload directo",
        "recursive-comparison": "el diff queda en el collector",
        "generated-entry-point": "generadas comparten el collector",
        "bdd-extension": "la inyección BDD pasa",
    },
}

FAILURE_LABELS = {
    "en": {
        "none": "none",
        "org.assertj.core.error.AssertJMultipleFailuresError": "soft aggregate",
        "org.opentest4j.AssertionFailedError": "hard assertion",
        "java.lang.AssertionError": "hard custom",
        "java.lang.IllegalStateException": "production error",
    },
    "es": {
        "none": "ninguno",
        "org.assertj.core.error.AssertJMultipleFailuresError": "agregado soft",
        "org.opentest4j.AssertionFailedError": "assertion hard",
        "java.lang.AssertionError": "custom hard",
        "java.lang.IllegalStateException": "error producción",
    },
}

OUTCOME_LABELS = {
    "en": {"pass": "pass", "failure": "fail", "error": "error"},
    "es": {"pass": "pasa", "failure": "falla", "error": "error"},
}


def esc(value) -> str:
    return html.escape(str(value), quote=True)


def fit(value: str, limit: int) -> str:
    return value if len(value) <= limit else value[: max(0, limit - 1)] + "…"


def svg_open(width: int, height: int) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img">\n'
        f'<rect width="{width}" height="{height}" fill="{BG}"/>\n'
    )


def text(x, y, value, size=14, weight=400, fill=TEXT, anchor="start") -> str:
    return (
        f'<text x="{x}" y="{y}" font-family="Inter, Arial, sans-serif" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{esc(value)}</text>\n'
    )


def badge(x, y, label, fill=GREEN_BG, color=GREEN, width=None) -> str:
    width = width or (len(label) * 7 + 18)
    return (
        f'<rect x="{x}" y="{y}" width="{width}" height="24" rx="12" fill="{fill}"/>\n'
        + text(x + width / 2, y + 16, label, 12, 700, color, "middle")
    )


def outcome_color(outcome: str) -> tuple[str, str]:
    if outcome == "pass":
        return GREEN, GREEN_BG
    if outcome == "failure":
        return RED, RED_BG
    return AMBER, AMBER_BG


def failure_label(row: dict, lang: str) -> str:
    return FAILURE_LABELS[lang].get(row["failureType"], row["failureType"].rsplit(".", 1)[-1])


def desktop(lang: str, matrix: dict) -> str:
    es = lang == "es"
    title = "Comportamiento real de AssertJ Soft Assertions" if es else "Real AssertJ Soft Assertions behavior"
    harness = matrix["harness"]
    subtitle = (
        f"{matrix['summary']['scenarios']} escenarios ejecutados con JUnit {harness['junitJupiter']}, AssertJ {harness['assertjCore']} y Surefire {harness['surefire']}"
        if es else
        f"{matrix['summary']['scenarios']} scenarios executed with JUnit {harness['junitJupiter']}, AssertJ {harness['assertjCore']} and Surefire {harness['surefire']}"
    )
    headers = ["escenario", "test", "soft", "primer fallo", "trampa verificada"] if es else ["scenario", "test", "soft", "first failure", "verified trap"]
    widths = [245, 70, 62, 132, 196]
    x0, y0, row_h = 28, 122, 31
    row_end = y0 + len(matrix["scenarios"]) * row_h
    summary_y = row_end + 25
    note_y = summary_y + 36
    height = note_y + 10
    out = svg_open(760, height)
    out += text(28, 42, title, 23, 800)
    out += text(28, 66, subtitle, 13, 400, MUTED)

    x = x0
    for width, header in zip(widths, headers):
        out += text(x + 6, 101, header, 11, 700, MUTED)
        x += width

    for index, row in enumerate(matrix["scenarios"]):
        y = y0 + index * row_h
        out += f'<line x1="{x0}" y1="{y - 12}" x2="732" y2="{y - 12}" stroke="{GRID}"/>\n'
        x = x0
        out += text(x + 6, y + 8, fit(row["label"], 42), 11, 650)
        x += widths[0]
        color, fill = outcome_color(row["outcome"])
        label = OUTCOME_LABELS[lang].get(row["outcome"], row["outcome"])
        out += badge(x + 5, y - 8, label, fill, color, width=54)
        x += widths[1]
        soft = str(row["softFailures"])
        out += text(x + widths[2] / 2, y + 8, soft, 12, 800, BLUE if row["softFailures"] else MUTED, "middle")
        x += widths[2]
        out += text(x + 5, y + 8, fit(failure_label(row, lang), 18), 10, 600)
        x += widths[3]
        out += text(x + 5, y + 8, fit(TRAPS[lang][row["id"]], 38), 10, 500, MUTED)

    summary = matrix["summary"]
    line = (
        f"{summary['matchedExpected']}/{summary['scenarios']} escenarios coinciden con el comportamiento esperado"
        if es else
        f"{summary['matchedExpected']}/{summary['scenarios']} scenarios match expected behavior"
    )
    out += badge(28, summary_y, line, width=390)
    failures = summary["failingScenarios"]
    errors = summary["errorScenarios"]
    if es:
        failure_word = "fallo intencionado" if failures == 1 else "fallos intencionados"
        error_word = "error intencionado" if errors == 1 else "errores intencionados"
        note = f"La ejecución Maven termina en 1 porque hay {failures} {failure_word} y {errors} {error_word}"
    else:
        failure_word = "failure" if failures == 1 else "failures"
        error_word = "error" if errors == 1 else "errors"
        note = f"Maven exits 1 because the harness expects {failures} {failure_word} and {errors} {error_word}"
    out += text(28, note_y, note, 11, 400, MUTED)
    out += "</svg>\n"
    return out


def mobile(lang: str, matrix: dict) -> str:
    es = lang == "es"
    title = "Soft Assertions: comportamiento" if es else "Soft Assertions behavior"
    subtitle = (
        f"{matrix['summary']['scenarios']} escenarios Surefire"
        if es else
        f"{matrix['summary']['scenarios']} Surefire scenarios"
    )
    height = 1090 + max(0, len(matrix["scenarios"]) - 17) * 54
    out = svg_open(430, height)
    out += text(22, 40, title, 22, 800)
    out += text(22, 64, subtitle, 13, 400, MUTED)
    y = 92
    for row in matrix["scenarios"]:
        color, fill = outcome_color(row["outcome"])
        out += f'<rect x="22" y="{y}" width="386" height="48" rx="9" fill="#f8fafc" stroke="{GRID}"/>\n'
        out += text(32, y + 18, fit(row["label"], 42), 11, 700)
        out += text(32, y + 38, fit(TRAPS[lang][row["id"]], 52), 10, 400, MUTED)
        label = OUTCOME_LABELS[lang].get(row["outcome"], row["outcome"])
        out += badge(326, y + 7, label, fill, color, width=66)
        soft_label = "soft" if lang == "en" else "soft"
        out += text(359, y + 40, f"{row['softFailures']} {soft_label}", 10, 800, BLUE if row["softFailures"] else MUTED, "middle")
        y += 54
    summary = matrix["summary"]
    line = (
        f"{summary['matchedExpected']}/{summary['scenarios']} coinciden"
        if es else
        f"{summary['matchedExpected']}/{summary['scenarios']} matched"
    )
    out += badge(22, y + 8, line, width=150)
    out += "</svg>\n"
    return out


def main() -> None:
    matrix = json.loads((RESULTS / "behavior-matrix.json").read_text(encoding="utf-8"))
    outputs = {
        "soft-assertions-behavior-matrix.svg": desktop("en", matrix),
        "soft-assertions-behavior-matrix.es.svg": desktop("es", matrix),
        "soft-assertions-behavior-matrix-mobile.svg": mobile("en", matrix),
        "soft-assertions-behavior-matrix-mobile.es.svg": mobile("es", matrix),
    }
    for name, content in outputs.items():
        (RESULTS / name).write_text(content, encoding="utf-8")
    print(f"wrote {len(outputs)} behavior SVG files")


if __name__ == "__main__":
    main()
