"""Render per-step timing of the verification jobs as stable SVG bar charts."""

import json
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "matrix-service-step-timing.json"

COLORS = {
    "init": "#1a73e8",
    "setup": "#9aa0a6",
    "harness": "#188038",
    "teardown": "#dadce0",
    "overhead": "#f1f3f4",
}

LABELS = {
    "en": {
        "title": "Where the verified job time goes",
        "measured": "Measured",
        "init": "Initialize containers",
        "setup": "CI setup",
        "harness": "Harness (npm ci + test)",
        "teardown": "Teardown",
        "overhead": "Runner overhead",
        "seconds": "s",
        "source": "Source: matrix-service-step-timing.json in this repository, fetched from the GitHub Actions API",
        "jobs": {
            ("union-env-service-matrix", "Test (postgres)"): "union · postgres",
            ("union-env-service-matrix", "Test (mysql)"): "union · mysql",
            ("object-service-matrix", "Test (postgres)"): "object · postgres",
            ("object-service-matrix", "Test (mysql)"): "object · mysql",
            ("dynamic-postgres-version-matrix", "Test (PostgreSQL 15)"): "dynamic · PG15",
            ("dynamic-postgres-version-matrix", "Test (PostgreSQL 16)"): "dynamic · PG16",
            ("dynamic-postgres-version-matrix", "Test (PostgreSQL 17)"): "dynamic · PG17",
            ("random-host-ports-service-matrix", "Test (postgres)"): "random ports · postgres",
            ("random-host-ports-service-matrix", "Test (mysql)"): "random ports · mysql",
        },
    },
    "es": {
        "title": "En qué se va el tiempo de los jobs verificados",
        "measured": "Medido",
        "init": "Inicializar contenedores",
        "setup": "setup CI",
        "harness": "Harness (npm ci + test)",
        "teardown": "cierre",
        "overhead": "overhead del runner",
        "seconds": "s",
        "source": "Fuente: matrix-service-step-timing.json en este repositorio, desde la API de GitHub Actions",
        "jobs": {
            ("union-env-service-matrix", "Test (postgres)"): "env unido · postgres",
            ("union-env-service-matrix", "Test (mysql)"): "env unido · mysql",
            ("object-service-matrix", "Test (postgres)"): "objetos · postgres",
            ("object-service-matrix", "Test (mysql)"): "objetos · mysql",
            ("dynamic-postgres-version-matrix", "Test (PostgreSQL 15)"): "dinámica · PG15",
            ("dynamic-postgres-version-matrix", "Test (PostgreSQL 16)"): "dinámica · PG16",
            ("dynamic-postgres-version-matrix", "Test (PostgreSQL 17)"): "dinámica · PG17",
            ("random-host-ports-service-matrix", "Test (postgres)"): "aleatorios · postgres",
            ("random-host-ports-service-matrix", "Test (mysql)"): "aleatorios · mysql",
        },
    },
}


def categorize(step_name: str) -> str:
    if step_name == "Initialize containers":
        return "init"
    if step_name in ("Stop containers", "Complete job"):
        return "teardown"
    if step_name == "Run npm ci" or step_name.startswith("Test database connection"):
        return "harness"
    return "setup"


def aggregate(job: dict) -> dict:
    totals = {"init": 0.0, "setup": 0.0, "harness": 0.0, "teardown": 0.0, "overhead": 0.0}
    for step in job["steps"]:
        totals[categorize(step["name"])] += step["durationSeconds"]
    accounted = sum(totals.values())
    totals["overhead"] = max(0.0, job["durationSeconds"] - accounted)
    return totals


def bar_segments(parts, x0: float, y: float, width_scale: float, bar_height: int, totals: dict, min_label_width: float) -> None:
    x = x0
    for category in ("init", "setup", "harness", "teardown", "overhead"):
        value = totals[category]
        if value <= 0:
            continue
        width = value * width_scale
        parts.append(
            f'<rect x="{x:.1f}" y="{y}" width="{width:.1f}" height="{bar_height}" fill="{COLORS[category]}"/>'
        )
        if width >= min_label_width and value >= 1:
            text_fill = "#ffffff" if category in ("init", "harness") else "#172033"
            parts.append(
                f'<text x="{x + width / 2:.1f}" y="{y + bar_height / 2 + 4}" font-family="Arial, sans-serif" font-size="12" font-weight="700" fill="{text_fill}" text-anchor="middle">{value:.0f}s</text>'
            )
        x += width


def legend(parts, labels: dict, x: int, y: int) -> None:
    offset = x
    for category in ("init", "setup", "harness", "teardown", "overhead"):
        parts.append(f'<rect x="{offset}" y="{y - 10}" width="12" height="12" rx="2" fill="{COLORS[category]}"/>')
        parts.append(
            f'<text x="{offset + 18}" y="{y}" font-family="Arial, sans-serif" font-size="13" fill="#172033">{escape(labels[category])}</text>'
        )
        offset += 18 + len(labels[category]) * 7 + 26


def render(lang: str) -> str:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    labels = LABELS[lang]
    width = 980
    label_x = 32
    bar_x = 220
    bar_max_width = 640.0
    bar_height = 22
    row_pitch = 40
    top = 118
    max_total = max(job["durationSeconds"] for job in data["jobs"])
    scale = bar_max_width / max_total
    height = top + row_pitch * len(data["jobs"]) + 52

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(labels["title"])}</title>',
        f'<desc id="desc">{escape(labels["measured"])} {escape(data["methodology"]["fetchedAt"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{label_x}" y="38" font-family="Arial, sans-serif" font-size="24" font-weight="700" fill="#172033">{escape(labels["title"])}</text>',
        f'<text x="{label_x}" y="62" font-family="Arial, sans-serif" font-size="14" fill="#5c667a">{escape(labels["measured"])}: {escape(data["methodology"]["fetchedAt"])} · ubuntu-26.04 · 9 jobs</text>',
    ]
    legend(parts, labels, label_x, 94)

    for index, job in enumerate(data["jobs"]):
        y = top + index * row_pitch
        totals = aggregate(job)
        name = labels["jobs"][(job["scenario"], job["name"])]
        total = job["durationSeconds"]
        parts.append(
            f'<text x="{label_x}" y="{y + bar_height / 2 + 5}" font-family="Consolas, monospace" font-size="13" fill="#172033">{escape(name)}</text>'
        )
        segments = []
        bar_segments(segments, bar_x, y, scale, bar_height, totals, 24)
        parts.extend(segments)
        bar_end = bar_x + total * scale
        parts.append(
            f'<text x="{bar_end + 10:.1f}" y="{y + bar_height / 2 + 5}" font-family="Arial, sans-serif" font-size="13" font-weight="700" fill="#172033">{total}{escape(labels["seconds"])}</text>'
        )

    footer_y = height - 18
    parts.extend([
        f'<text x="{label_x}" y="{footer_y}" font-family="Arial, sans-serif" font-size="12" fill="#5c667a">{escape(labels["source"])}</text>',
        '</svg>',
    ])
    return "\n".join(parts) + "\n"


def render_mobile(lang: str) -> str:
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    labels = LABELS[lang]
    width = 420
    margin = 20
    bar_max_width = float(width - margin * 2 - 44)
    bar_height = 20
    row_pitch = 64
    max_total = max(job["durationSeconds"] for job in data["jobs"])
    scale = bar_max_width / max_total

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="10" viewBox="0 0 {width} 10" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(labels["title"])}</title>',
        f'<desc id="desc">{escape(labels["measured"])} {escape(data["methodology"]["fetchedAt"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{margin}" y="30" font-family="Arial, sans-serif" font-size="18" font-weight="700" fill="#172033">{escape(labels["title"])}</text>',
        f'<text x="{margin}" y="52" font-family="Arial, sans-serif" font-size="12" fill="#5c667a">{escape(labels["measured"])}: {escape(data["methodology"]["fetchedAt"])} · ubuntu-26.04 · 9 jobs</text>',
    ]

    # Vertical legend, two columns.
    legend_y = 78
    positions = [("init", margin, legend_y), ("setup", margin + 200, legend_y), ("harness", margin, legend_y + 20), ("teardown", margin + 200, legend_y + 20), ("overhead", margin, legend_y + 40)]
    for category, lx, ly in positions:
        parts.append(f'<rect x="{lx}" y="{ly - 10}" width="11" height="11" rx="2" fill="{COLORS[category]}"/>')
        parts.append(
            f'<text x="{lx + 16}" y="{ly}" font-family="Arial, sans-serif" font-size="12" fill="#172033">{escape(labels[category])}</text>'
        )

    y = legend_y + 62
    rows = []
    for job in data["jobs"]:
        totals = aggregate(job)
        name = labels["jobs"][(job["scenario"], job["name"])]
        total = job["durationSeconds"]
        rows.append(
            f'<text x="{margin}" y="{y}" font-family="Consolas, monospace" font-size="13" fill="#172033">{escape(name)}</text>'
        )
        rows.append(
            f'<text x="{width - margin}" y="{y}" font-family="Arial, sans-serif" font-size="13" font-weight="700" fill="#172033" text-anchor="end">{total}{escape(labels["seconds"])}</text>'
        )
        bar_y = y + 8
        segments = []
        bar_segments(segments, margin, bar_y, scale, bar_height, totals, 22)
        rows.extend(segments)
        y += row_pitch

    height = y + 48
    parts[0] = parts[0].replace('height="10" viewBox="0 0 420 10"', f'height="{height}" viewBox="0 0 420 {height}"')
    parts.extend(rows)
    import textwrap
    footer_lines = textwrap.wrap(labels["source"], width=62) or [""]
    footer_y = height - 10 - 14 * (len(footer_lines) - 1)
    for line in footer_lines:
        parts.append(
            f'<text x="{margin}" y="{footer_y}" font-family="Arial, sans-serif" font-size="11" fill="#5c667a">{escape(line)}</text>'
        )
        footer_y += 14
    parts.append('</svg>')
    return "\n".join(parts) + "\n"


def main() -> None:
    (HERE / "matrix-service-step-timing.svg").write_text(render("en"), encoding="utf-8")
    (HERE / "matrix-service-step-timing.es.svg").write_text(render("es"), encoding="utf-8")
    (HERE / "matrix-service-step-timing-mobile.svg").write_text(render_mobile("en"), encoding="utf-8")
    (HERE / "matrix-service-step-timing-mobile.es.svg").write_text(render_mobile("es"), encoding="utf-8")
    for name in ("matrix-service-step-timing.svg", "matrix-service-step-timing.es.svg", "matrix-service-step-timing-mobile.svg", "matrix-service-step-timing-mobile.es.svg"):
        text = (HERE / name).read_text(encoding="utf-8")
        import re
        dims = re.search(r'width="(\d+)" height="(\d+)"', text)
        print(name, dims.group(1), dims.group(2))


if __name__ == "__main__":
    main()
