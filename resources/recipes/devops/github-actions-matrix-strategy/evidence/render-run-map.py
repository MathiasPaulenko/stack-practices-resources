"""Render the service-matrix evidence JSON as stable SVG run maps."""

import json
import textwrap
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "matrix-service-runs.json"

LABELS = {
    "en": {
        "title": "Verified GitHub Actions run map",
        "measured": "Measured",
        "run": "run",
        "success": "success",
        "failure": "failure",
        "skipped": "skipped",
        "source": "Source: matrix-service-runs.json in this repository",
        "rows": {
            "union-env-service-matrix": [
                "PostgreSQL 16 healthy; MySQL 8 healthy",
                "Both images received the union env mapping",
            ],
            "object-service-matrix": [
                "PostgreSQL 16 healthy; MySQL 8 healthy",
                "Each image received only its own env mapping",
            ],
            "dynamic-postgres-version-matrix": [
                "PostgreSQL 15, 16 and 17 healthy",
                "The version axis came from JSON",
            ],
            "random-host-ports-service-matrix": [
                "Both engines connected through assigned host port 32768",
                "job.services.db.ports[matrix.db-port] resolved the random port",
            ],
            "legacy-string-env-matrix": [
                "Template validation failed before either job ran",
                "A multiline string is not a service env mapping",
            ],
            "empty-dynamic-matrix": [
                "Guarded job skipped; unguarded job failed evaluation",
                "Matrix vector 'postgres-version' does not contain any values",
            ],
        },
    },
    "es": {
        "title": "Runs verificados en GitHub Actions",
        "measured": "Medido",
        "run": "run",
        "success": "success",
        "failure": "failure",
        "skipped": "skipped",
        "source": "Fuente: matrix-service-runs.json en este repositorio",
        "rows": {
            "union-env-service-matrix": [
                "PostgreSQL 16 healthy; MySQL 8 healthy",
                "Ambas imágenes recibieron el mapping env unido",
            ],
            "object-service-matrix": [
                "PostgreSQL 16 healthy; MySQL 8 healthy",
                "Cada imagen recibió solo su propio mapping env",
            ],
            "dynamic-postgres-version-matrix": [
                "PostgreSQL 15, 16 y 17 healthy",
                "El eje de versiones vino de JSON",
            ],
            "random-host-ports-service-matrix": [
                "Ambos motores conectaron por el puerto asignado 32768",
                "job.services.db.ports[matrix.db-port] resolvió el puerto aleatorio",
            ],
            "legacy-string-env-matrix": [
                "La validación del template falló antes de ejecutar jobs",
                "Un string multilínea no es un mapping env de servicio",
            ],
            "empty-dynamic-matrix": [
                "Job con guarda skipped; job sin guarda falló al evaluarse",
                "Matrix vector 'postgres-version' does not contain any values",
            ],
        },
    },
}

SCENARIO_NAMES = {
    "en": {
        "union-env-service-matrix": "Union env",
        "object-service-matrix": "Object entries",
        "dynamic-postgres-version-matrix": "Dynamic versions",
        "random-host-ports-service-matrix": "Random host ports",
        "legacy-string-env-matrix": "Legacy string env",
        "empty-dynamic-matrix": "Empty matrix",
    },
    "es": {
        "union-env-service-matrix": "env unido",
        "object-service-matrix": "objetos",
        "dynamic-postgres-version-matrix": "versiones dinámicas",
        "random-host-ports-service-matrix": "puertos aleatorios",
        "legacy-string-env-matrix": "env legado",
        "empty-dynamic-matrix": "matrix vacía",
    },
}


def render(lang: str) -> str:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    labels = LABELS[lang]
    width = 980
    row_height = 54
    top = 92
    height = top + row_height * len(data["runs"]) + 48
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(labels["title"])}</title>',
        f'<desc id="desc">{escape(labels["measured"])} {escape(data["methodology"]["measuredAt"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="32" y="38" font-family="Arial, sans-serif" font-size="24" font-weight="700" fill="#172033">{escape(labels["title"])}</text>',
        f'<text x="32" y="64" font-family="Arial, sans-serif" font-size="14" fill="#5c667a">{escape(labels["measured"])}: {escape(data["methodology"]["measuredAt"])} · ubuntu-26.04 · workflow_dispatch</text>',
    ]

    for index, run in enumerate(data["runs"]):
        y = top + index * row_height
        conclusion = run["conclusion"]
        color = "#188038" if conclusion == "success" else "#c5221f"
        soft = "#e8f5ec" if conclusion == "success" else "#fdeceb"
        scenario = run["scenario"]
        lines = labels["rows"][scenario]
        parts.extend([
            f'<rect x="32" y="{y}" width="916" height="44" rx="8" fill="{soft}"/>',
            f'<text x="48" y="{y + 19}" font-family="Consolas, monospace" font-size="14" font-weight="700" fill="#172033">{escape(SCENARIO_NAMES[lang][scenario])}</text>',
            f'<text x="48" y="{y + 36}" font-family="Consolas, monospace" font-size="13" fill="#5c667a">{escape(labels["run"])} {run["runId"]}</text>',
            f'<rect x="238" y="{y + 9}" width="74" height="24" rx="12" fill="{color}"/>',
            f'<text x="275" y="{y + 26}" font-family="Arial, sans-serif" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle">{escape(labels[conclusion])}</text>',
            f'<text x="330" y="{y + 18}" font-family="Arial, sans-serif" font-size="14" fill="#172033">{escape(lines[0])}</text>',
            f'<text x="330" y="{y + 36}" font-family="Arial, sans-serif" font-size="13" fill="#5c667a">{escape(lines[1])}</text>',
        ])

    footer_y = height - 20
    parts.extend([
        f'<text x="32" y="{footer_y}" font-family="Arial, sans-serif" font-size="13" fill="#5c667a">{escape(labels["source"])}</text>',
        '</svg>',
    ])
    return "\n".join(parts) + "\n"


def render_mobile(lang: str) -> str:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    labels = LABELS[lang]
    width = 420
    y = 82
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="10" viewBox="0 0 {width} 10" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(labels["title"])}</title>',
        f'<desc id="desc">{escape(labels["measured"])} {escape(data["methodology"]["measuredAt"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="20" y="32" font-family="Arial, sans-serif" font-size="20" font-weight="700" fill="#172033">{escape(labels["title"])}</text>',
        f'<text x="20" y="56" font-family="Arial, sans-serif" font-size="13" fill="#5c667a">{escape(labels["measured"])}: {escape(data["methodology"]["measuredAt"])} · ubuntu-26.04</text>',
    ]
    rows = []

    for run in data["runs"]:
        conclusion = run["conclusion"]
        color = "#188038" if conclusion == "success" else "#c5221f"
        soft = "#e8f5ec" if conclusion == "success" else "#fdeceb"
        scenario = run["scenario"]
        wrapped = []
        for line in labels["rows"][scenario]:
            wrapped.extend(textwrap.wrap(line, width=40) or [""])
        card_height = 66 + len(wrapped) * 20
        row_parts = [
            f'<rect x="20" y="{y}" width="380" height="{card_height}" rx="8" fill="{soft}"/>',
            f'<text x="34" y="{y + 23}" font-family="Consolas, monospace" font-size="15" font-weight="700" fill="#172033">{escape(SCENARIO_NAMES[lang][scenario])}</text>',
            f'<rect x="292" y="{y + 10}" width="92" height="23" rx="11.5" fill="{color}"/>',
            f'<text x="338" y="{y + 26}" font-family="Arial, sans-serif" font-size="13" font-weight="700" fill="#ffffff" text-anchor="middle">{escape(labels[conclusion])}</text>',
            f'<text x="34" y="{y + 43}" font-family="Consolas, monospace" font-size="13" fill="#5c667a">{escape(labels["run"])} {run["runId"]}</text>',
        ]
        text_y = y + 66
        for line in wrapped:
            row_parts.append(
                f'<text x="34" y="{text_y}" font-family="Arial, sans-serif" font-size="15" fill="#172033">{escape(line)}</text>'
            )
            text_y += 20
        rows.extend(row_parts)
        y += card_height + 12

    height = y + 28
    parts[0] = parts[0].replace('height="10" viewBox="0 0 420 10"', f'height="{height}" viewBox="0 0 420 {height}"')
    parts.extend(rows)
    parts.extend([
        f'<text x="20" y="{height - 12}" font-family="Arial, sans-serif" font-size="12" fill="#5c667a">{escape(labels["source"])}</text>',
        '</svg>',
    ])
    return "\n".join(parts) + "\n"


def main() -> None:
    (HERE / "matrix-service-run-map.svg").write_text(render("en"), encoding="utf-8")
    (HERE / "matrix-service-run-map.es.svg").write_text(render("es"), encoding="utf-8")
    (HERE / "matrix-service-run-map-mobile.svg").write_text(render_mobile("en"), encoding="utf-8")
    (HERE / "matrix-service-run-map-mobile.es.svg").write_text(render_mobile("es"), encoding="utf-8")


if __name__ == "__main__":
    main()
