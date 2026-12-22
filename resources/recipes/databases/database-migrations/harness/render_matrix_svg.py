#!/usr/bin/env python3
"""Render the measured migration-runner matrix as desktop and mobile SVGs."""

from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
ASSETS = ROOT / "assets"

TOOLS = ["flyway", "alembic", "liquibase", "sequelize"]
TOOL_LABELS = {
    "flyway": "Flyway 13.14",
    "alembic": "Alembic 1.14",
    "liquibase": "Liquibase 5.0.5",
    "sequelize": "Sequelize CLI 6.6.2",
}
SCENARIO_KEYS = [
    "clean apply",
    "checksum drift",
    "failed migration atomicity",
    "CREATE INDEX CONCURRENTLY",
    "adopt existing schema",
    "native rollback",
    "concurrent deploy race",
    "autogenerate rename",
]
SCENARIO_LABELS = {
    "en": {
        "clean apply": "Clean apply",
        "checksum drift": "Checksum drift",
        "failed migration atomicity": "Failure atomicity",
        "CREATE INDEX CONCURRENTLY": "Concurrent index",
        "adopt existing schema": "Adopt existing DB",
        "native rollback": "Native rollback",
        "concurrent deploy race": "Deploy race",
        "autogenerate rename": "Autogen rename",
    },
    "es": {
        "clean apply": "Aplicación limpia",
        "checksum drift": "Deriva de checksum",
        "failed migration atomicity": "Atomicidad en fallo",
        "CREATE INDEX CONCURRENTLY": "Índice concurrente",
        "adopt existing schema": "Adoptar BD existente",
        "native rollback": "Rollback nativo",
        "concurrent deploy race": "Carrera de despliegue",
        "autogenerate rename": "Rename autogenerado",
    },
}
SIGNALS = {
    "pass": ("pass", "good"),
    "detected": ("detected", "good"),
    "not detected": ("not detected", "bad"),
    "missed": ("missed", "bad"),
    "atomic": ("atomic", "good"),
    "partial": ("partial", "bad"),
    "unexpected": ("check receipt", "bad"),
    "self-blocked": ("self-blocked", "bad"),
    "self-blocks by default": ("deadlock default", "bad"),
    "baseline command": ("baseline", "good"),
    "stamp command": ("stamp", "good"),
    "mark-next-changeset-ran": ("mark-next", "good"),
    "manual history seed": ("manual seed", "warn"),
    "blocked by default": ("blocked default", "warn"),
    "runs": ("runs", "good"),
    "unsupported in OSS": ("not in OSS", "bad"),
    "supported": ("supported", "good"),
    "conditional": ("conditional", "warn"),
    "waits then no-op": ("waits, no-op", "good"),
    "cold-init race failure": ("cold race fails", "bad"),
    "no lock; duplicate history": ("no lock", "bad"),
    "drop + add": ("drop + add", "warn"),
    "n/a": ("n/a", "muted"),
}
SIGNAL_LABELS_ES = {
    "pass": "correcto",
    "detected": "detectado",
    "not detected": "no detectado",
    "missed": "omitido",
    "atomic": "atómica",
    "partial": "parcial",
    "unexpected": "ver recibo",
    "self-blocked": "autobloqueado",
    "self-blocks by default": "bloqueo por defecto",
    "baseline command": "baseline",
    "stamp command": "stamp",
    "mark-next-changeset-ran": "mark-next",
    "manual history seed": "semilla manual",
    "blocked by default": "bloqueado por defecto",
    "runs": "funciona",
    "unsupported in OSS": "no en OSS",
    "supported": "soportado",
    "conditional": "condicional",
    "waits then no-op": "espera, no-op",
    "cold-init race failure": "falla en frío",
    "no lock; duplicate history": "sin lock",
    "drop + add": "drop + add",
    "n/a": "n/a",
}
COLORS = {
    "good": ("#dcfce7", "#166534", "#86efac"),
    "warn": ("#fef3c7", "#92400e", "#fcd34d"),
    "bad": ("#fee2e2", "#991b1b", "#fca5a5"),
    "muted": ("#f1f5f9", "#64748b", "#cbd5e1"),
}
INK = "#0f172a"
MUTED = "#64748b"
GRID = "#dbe4ef"
BG = "#ffffff"


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def load() -> dict[tuple[str, str], dict]:
    rows = json.loads((RESULTS / "matrix.json").read_text(encoding="utf-8"))
    return {(row["scenario"], row["tool"]): row for row in rows}


def cell(data: dict[tuple[str, str], dict], scenario: str, tool: str, lang: str = "en") -> tuple[str, str, dict | None]:
    row = data.get((scenario, tool))
    if row is None:
        return ("sin ejecutar" if lang == "es" else "not run"), "muted", None
    label, tone = SIGNALS.get(row["signal"], (row["signal"], "warn"))
    if lang == "es":
        label = SIGNAL_LABELS_ES.get(row["signal"], label)
    if not row.get("verified", True) and row["signal"] != "n/a":
        tone = "muted"
        label = label + "?"
    return label, tone, row


def render_desktop(data: dict[tuple[str, str], dict], lang: str = "en") -> str:
    width = 1120
    left = 270
    col_w = 200
    header_h = 86
    row_h = 62
    footer_h = 48
    height = header_h + row_h * len(SCENARIO_KEYS) + footer_h
    if lang == "es":
        title = "Comportamiento medido de runners de migración"
        meta_title = "Matriz medida de comportamiento de runners de migración"
        desc = "Comparación de Flyway, Alembic, Liquibase y Sequelize medida en PostgreSQL 16.6."
        subtitle = "PostgreSQL 16.6 · mismo cambio canónico de esquema · generado desde results/matrix.json"
    else:
        title = "Measured migration-runner behavior"
        meta_title = "Measured migration runner behavior matrix"
        desc = "Comparison of Flyway, Alembic, Liquibase and Sequelize behavior measured on PostgreSQL 16.6."
        subtitle = "PostgreSQL 16.6 · same canonical schema change · generated from results/matrix.json"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(meta_title)}</title>',
        f'<desc id="desc">{esc(desc)}</desc>',
        f'<rect width="{width}" height="{height}" fill="{BG}"/>',
        f'<text x="24" y="32" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="20" font-weight="700" fill="{INK}">{esc(title)}</text>',
        f'<text x="24" y="55" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="13" fill="{MUTED}">{esc(subtitle)}</text>',
    ]
    for index, tool in enumerate(TOOLS):
        x = left + index * col_w
        out.append(f'<text x="{x + col_w / 2}" y="78" text-anchor="middle" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="14" font-weight="700" fill="{INK}">{esc(TOOL_LABELS[tool])}</text>')
    y0 = header_h
    for row_index, scenario in enumerate(SCENARIO_KEYS):
        label = SCENARIO_LABELS[lang][scenario]
        y = y0 + row_index * row_h
        if row_index % 2 == 0:
            out.append(f'<rect x="12" y="{y}" width="{width - 24}" height="{row_h}" rx="10" fill="#f8fafc"/>')
        out.append(f'<text x="24" y="{y + 38}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="15" font-weight="650" fill="{INK}">{esc(label)}</text>')
        for col_index, tool in enumerate(TOOLS):
            value, tone, row = cell(data, scenario, tool, lang)
            fill, ink, stroke = COLORS[tone]
            x = left + col_index * col_w + 10
            cy = y + 10
            out.append(f'<rect x="{x}" y="{cy}" width="{col_w - 20}" height="42" rx="9" fill="{fill}" stroke="{stroke}"/>')
            out.append(f'<text x="{x + (col_w - 20) / 2}" y="{cy + 27}" text-anchor="middle" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="13" font-weight="700" fill="{ink}">{esc(value)}</text>')
    footer_y = height - 18
    footer = "«n/a» significa que el harness no afirma esa celda; los recibos verificados están en results/receipts/." if lang == "es" else "“n/a” means the harness does not claim the cell; receipts for verified cells live in results/receipts/."
    out.append(f'<text x="24" y="{footer_y}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="12" fill="{MUTED}">{esc(footer)}</text>')
    out.append('</svg>')
    return "\n".join(out) + "\n"


def render_mobile(data: dict[tuple[str, str], dict], lang: str = "en") -> str:
    width = 430
    top = 76
    card_gap = 18
    row_h = 34
    card_head = 42
    card_h = card_head + row_h * len(SCENARIO_KEYS) + 14
    height = top + card_h * len(TOOLS) + card_gap * (len(TOOLS) - 1) + 34
    if lang == "es":
        title = "Runners de migración medidos"
        meta_title = "Matriz medida de runners de migración, versión móvil"
        desc = "Disposición en tarjetas de comportamientos medidos en PostgreSQL 16.6."
        subtitle = "Medido en PostgreSQL 16.6 · generado desde matrix.json"
    else:
        title = "Migration-runner behavior"
        meta_title = "Measured migration runner behavior matrix, mobile version"
        desc = "Mobile card layout of migration-runner behaviors measured on PostgreSQL 16.6."
        subtitle = "Measured on PostgreSQL 16.6 · generated from matrix.json"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(meta_title)}</title>',
        f'<desc id="desc">{esc(desc)}</desc>',
        f'<rect width="{width}" height="{height}" fill="{BG}"/>',
        f'<text x="18" y="30" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="19" font-weight="700" fill="{INK}">{esc(title)}</text>',
        f'<text x="18" y="54" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="12" fill="{MUTED}">{esc(subtitle)}</text>',
    ]
    y = top
    for tool in TOOLS:
        out.append(f'<rect x="12" y="{y}" width="{width - 24}" height="{card_h}" rx="14" fill="#f8fafc" stroke="{GRID}"/>')
        out.append(f'<text x="26" y="{y + 28}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="16" font-weight="750" fill="{INK}">{esc(TOOL_LABELS[tool])}</text>')
        row_y = y + card_head
        for scenario in SCENARIO_KEYS:
            label = SCENARIO_LABELS[lang][scenario]
            value, tone, row = cell(data, scenario, tool, lang)
            fill, ink, stroke = COLORS[tone]
            out.append(f'<text x="26" y="{row_y + 21}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="12" fill="{MUTED}">{esc(label)}</text>')
            out.append(f'<rect x="210" y="{row_y + 5}" width="180" height="24" rx="7" fill="{fill}" stroke="{stroke}"/>')
            out.append(f'<text x="300" y="{row_y + 22}" text-anchor="middle" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="11" font-weight="700" fill="{ink}">{esc(value)}</text>')
            row_y += row_h
        y += card_h + card_gap
    out.append('</svg>')
    return "\n".join(out) + "\n"


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    data = load()
    for lang in ["en", "es"]:
        suffix = "" if lang == "en" else ".es"
        (ASSETS / f"migration-runner-matrix{suffix}.svg").write_text(render_desktop(data, lang), encoding="utf-8", newline="\n")
        (ASSETS / f"migration-runner-matrix-mobile{suffix}.svg").write_text(render_mobile(data, lang), encoding="utf-8", newline="\n")
    print("rendered migration-runner-matrix SVGs in English and Spanish")


if __name__ == "__main__":
    main()
