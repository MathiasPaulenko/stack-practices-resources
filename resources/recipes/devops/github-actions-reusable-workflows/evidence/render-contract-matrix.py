"""Render workflow_call contract evidence as SVG matrices."""

import json
import textwrap
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "workflow-call-contract-runs.json"

LABELS = {
    "en": {
        "title": "Verified workflow_call contract runs",
        "measured": "Measured",
        "run": "run",
        "success": "success",
        "failure": "failure",
        "startup_failure": "startup failure",
        "source": "Source: workflow-call-contract-runs.json in this repository",
    },
    "es": {
        "title": "Runs verificados del contrato workflow_call",
        "measured": "Medido",
        "run": "run",
        "success": "success",
        "failure": "failure",
        "startup_failure": "startup failure",
        "source": "Fuente: workflow-call-contract-runs.json en este repositorio",
    },
}

SCENARIO_NAMES = {
    "en": {
        "happy-path": "Happy path",
        "missing-required-input": "Missing input",
        "wrong-input-type": "Wrong type",
        "secret-omitted": "Secret omitted",
        "secret-empty": "Secret empty",
        "environment-secrets": "Environments",
        "matrix-output-aggregation": "Matrix outputs",
        "permissions-narrowing": "Permissions",
        "rerun-semantics": "Re-runs",
    },
    "es": {
        "happy-path": "Happy path",
        "missing-required-input": "Input ausente",
        "wrong-input-type": "Tipo incorrecto",
        "secret-omitted": "Secret omitido",
        "secret-empty": "Secret vacío",
        "environment-secrets": "Environments",
        "matrix-output-aggregation": "Outputs matrix",
        "permissions-narrowing": "Permissions",
        "rerun-semantics": "Re-runs",
    },
}

FINDINGS = {
    "en": {
        "happy-path": "Inputs and the secret crossed; caller env did not. Checkout used the consumer repo.",
        "missing-required-input": "Validation failed before any runner job: required input app-name was absent.",
        "wrong-input-type": "The string 'yes' was rejected for a boolean input before startup.",
        "secret-omitted": "A missing required secret mapping is caller-side validation failure.",
        "secret-empty": "A mapped but unresolved secret passed validation and arrived empty at runtime.",
        "environment-secrets": "staging overrode the repository secret; the non-environment job missed the env-only secret.",
        "matrix-output-aggregation": "fast won this run, slow won another; the empty final cell never erased either value.",
        "permissions-narrowing": "The callee could not upgrade actions:none to actions:read; validation failed.",
        "rerun-semantics": "Re-run failed kept the original SHA; re-run all resolved the moved branch again.",
    },
    "es": {
        "happy-path": "Inputs y secret cruzaron; el env del caller no. Checkout usó el repo consumer.",
        "missing-required-input": "La validación falló antes de crear jobs: faltaba el input obligatorio app-name.",
        "wrong-input-type": "El string 'yes' fue rechazado para un input boolean antes del startup.",
        "secret-omitted": "Un mapping obligatorio ausente es un fallo de validación del caller.",
        "secret-empty": "Un secret mapeado pero sin resolver pasó validación y llegó vacío en runtime.",
        "environment-secrets": "staging pisó el secret del repo; el job sin environment no tuvo el secret env-only.",
        "matrix-output-aggregation": "fast ganó este run y slow otro; la celda vacía final nunca borró el valor.",
        "permissions-narrowing": "El callee no pudo subir de actions:none a actions:read; falló la validación.",
        "rerun-semantics": "Re-run failed conservó el SHA original; re-run all resolvió otra vez la rama movida.",
    },
}


def color_for(conclusion: str) -> tuple[str, str]:
    if conclusion == "success":
        return "#188038", "#e8f5ec"
    if conclusion == "startup_failure":
        return "#b06000", "#fff4df"
    return "#c5221f", "#fdeceb"


def load() -> dict:
    return json.loads(SOURCE.read_text(encoding="utf-8"))


def runner_label(data: dict) -> str:
    return data["methodology"]["runner"].split(",", 1)[0].removeprefix("GitHub-hosted ")


def render(lang: str) -> str:
    data = load()
    labels = LABELS[lang]
    runner = runner_label(data)
    trigger = data["methodology"]["trigger"]
    width = 980
    row_height = 58
    top = 94
    height = top + row_height * len(data["scenarios"]) + 50
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(labels["title"])}</title>',
        f'<desc id="desc">{escape(labels["measured"])} {escape(data["methodology"]["measuredAt"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="32" y="38" font-family="Arial, sans-serif" font-size="24" font-weight="700" fill="#172033">{escape(labels["title"])}</text>',
        f'<text x="32" y="64" font-family="Arial, sans-serif" font-size="14" fill="#5c667a">{escape(labels["measured"])}: {escape(data["methodology"]["measuredAt"])} · {escape(runner)} · {escape(trigger)}</text>',
    ]
    for index, scenario in enumerate(data["scenarios"]):
        y = top + index * row_height
        conclusion = scenario["conclusion"]
        color, soft = color_for(conclusion)
        status_width = 106 if conclusion == "startup_failure" else 78
        parts.extend([
            f'<rect x="32" y="{y}" width="916" height="48" rx="8" fill="{soft}"/>',
            f'<text x="48" y="{y + 20}" font-family="Consolas, monospace" font-size="14" font-weight="700" fill="#172033">{escape(SCENARIO_NAMES[lang][scenario["id"]])}</text>',
            f'<text x="48" y="{y + 38}" font-family="Consolas, monospace" font-size="12" fill="#5c667a">{escape(labels["run"])} {scenario["runId"]}</text>',
            f'<rect x="210" y="{y + 10}" width="{status_width}" height="25" rx="12.5" fill="{color}"/>',
            f'<text x="{210 + status_width / 2}" y="{y + 27}" font-family="Arial, sans-serif" font-size="12" font-weight="700" fill="#ffffff" text-anchor="middle">{escape(labels[conclusion])}</text>',
            f'<text x="335" y="{y + 29}" font-family="Arial, sans-serif" font-size="14" fill="#172033">{escape(FINDINGS[lang][scenario["id"]])}</text>',
        ])
    parts.extend([
        f'<text x="32" y="{height - 20}" font-family="Arial, sans-serif" font-size="13" fill="#5c667a">{escape(labels["source"])}</text>',
        '</svg>',
    ])
    return "\n".join(parts) + "\n"


def render_mobile(lang: str) -> str:
    data = load()
    labels = LABELS[lang]
    runner = runner_label(data)
    width = 420
    y = 86
    cards = []
    for scenario in data["scenarios"]:
        conclusion = scenario["conclusion"]
        color, soft = color_for(conclusion)
        lines = textwrap.wrap(FINDINGS[lang][scenario["id"]], width=39) or [""]
        card_height = 69 + len(lines) * 19
        row = [
            f'<rect x="20" y="{y}" width="380" height="{card_height}" rx="8" fill="{soft}"/>',
            f'<text x="34" y="{y + 23}" font-family="Consolas, monospace" font-size="15" font-weight="700" fill="#172033">{escape(SCENARIO_NAMES[lang][scenario["id"]])}</text>',
            f'<rect x="292" y="{y + 10}" width="92" height="23" rx="11.5" fill="{color}"/>',
            f'<text x="338" y="{y + 26}" font-family="Arial, sans-serif" font-size="12" font-weight="700" fill="#ffffff" text-anchor="middle">{escape(labels[conclusion])}</text>',
            f'<text x="34" y="{y + 43}" font-family="Consolas, monospace" font-size="12" fill="#5c667a">{escape(labels["run"])} {scenario["runId"]}</text>',
        ]
        text_y = y + 68
        for line in lines:
            row.append(f'<text x="34" y="{text_y}" font-family="Arial, sans-serif" font-size="14" fill="#172033">{escape(line)}</text>')
            text_y += 19
        cards.extend(row)
        y += card_height + 12
    height = y + 24
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(labels["title"])}</title>',
        f'<desc id="desc">{escape(labels["measured"])} {escape(data["methodology"]["measuredAt"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="20" y="32" font-family="Arial, sans-serif" font-size="18" font-weight="700" fill="#172033">{escape(labels["title"])}</text>',
        f'<text x="20" y="57" font-family="Arial, sans-serif" font-size="13" fill="#5c667a">{escape(labels["measured"])}: {escape(data["methodology"]["measuredAt"])} · {escape(runner)}</text>',
        *cards,
        f'<text x="20" y="{height - 12}" font-family="Arial, sans-serif" font-size="12" fill="#5c667a">{escape(labels["source"])}</text>',
        '</svg>',
    ]
    return "\n".join(parts) + "\n"


def main() -> None:
    for lang, suffix in [("en", ""), ("es", ".es")]:
        (HERE / f"workflow-call-contract-matrix{suffix}.svg").write_text(render(lang), encoding="utf-8", newline="\n")
        (HERE / f"workflow-call-contract-matrix-mobile{suffix}.svg").write_text(render_mobile(lang), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
