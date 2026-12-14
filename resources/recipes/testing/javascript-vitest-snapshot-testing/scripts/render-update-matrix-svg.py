"""Render localized desktop and mobile SVGs from the measured update matrix."""
from __future__ import annotations

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"
MATRIX_PATH = ARTIFACTS / "update-matrix.json"

MODES = [
    ("local", "local default"),
    ("ci", "CI default"),
    ("new", "--update=new"),
    ("all", "--update=all"),
    ("none", "--update=none"),
]
STATES = ["missing", "changed", "obsolete"]

STRINGS = {
    "en": {
        "title": "Vitest snapshot update matrix",
        "subtitle": "{count} controlled runs · Vitest {vitest} · React {react}",
        "states": {"missing": "Missing", "changed": "Changed", "obsolete": "Obsolete"},
        "modes": {
            "local": "Local default",
            "ci": "CI default",
            "new": "--update=new",
            "all": "--update=all",
            "none": "--update=none",
        },
        "effects": {
            "created": "created",
            "absent": "absent",
            "unchanged": "unchanged",
            "updated": "updated",
            "deleted": "deleted",
            "warning": "warning only",
        },
        "legend_write": "exit 0 + filesystem change",
        "legend_warn": "exit 0 + obsolete warning",
        "legend_fail": "exit 1 + no write",
        "source": "Source: update-matrix.json · measured {date}",
        "aria": "Measured matrix of Vitest snapshot update behavior by starting state and mode",
    },
    "es": {
        "title": "Matriz de actualización de snapshots en Vitest",
        "subtitle": "{count} ejecuciones controladas · Vitest {vitest} · React {react}",
        "states": {"missing": "Ausente", "changed": "Cambiado", "obsolete": "Obsoleto"},
        "modes": {
            "local": "Local por defecto",
            "ci": "CI por defecto",
            "new": "--update=new",
            "all": "--update=all",
            "none": "--update=none",
        },
        "effects": {
            "created": "creado",
            "absent": "ausente",
            "unchanged": "sin cambios",
            "updated": "actualizado",
            "deleted": "eliminado",
            "warning": "solo aviso",
        },
        "legend_write": "exit 0 + cambio en disco",
        "legend_warn": "exit 0 + aviso de obsoleto",
        "legend_fail": "exit 1 sin escritura",
        "source": "Fuente: update-matrix.json · medida el {date}",
        "aria": "Matriz medida del comportamiento de actualización de snapshots de Vitest por estado inicial y modo",
    },
}

COLORS = {
    "write": {"fill": "#ecfdf3", "stroke": "#12b76a", "text": "#067647"},
    "warn": {"fill": "#fffaeb", "stroke": "#f79009", "text": "#93370d"},
    "fail": {"fill": "#fef3f2", "stroke": "#d92d20", "text": "#b42318"},
}
INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d0d5dd"
FONT = "Inter,Arial,sans-serif"
MONO = "Consolas,Menlo,monospace"


def esc(value: str) -> str:
    return html.escape(value, quote=True)


def text(x: float, y: float, value: str, size: int, fill: str = INK, weight: int = 400, family: str = FONT, anchor: str = "start") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" '
        f'fill="{fill}" font-weight="{weight}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def rect(x: float, y: float, width: float, height: float, fill: str, stroke: str = "none", radius: float = 0, width_stroke: float = 1) -> str:
    return (
        f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}" '
        f'fill="{fill}" rx="{radius}" stroke="{stroke}" stroke-width="{width_stroke}"/>'
    )


def load_matrix() -> tuple[dict, dict[tuple[str, str], dict]]:
    data = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
    rows: dict[tuple[str, str], dict] = {}
    for row in data["results"]:
        if row["ci"]:
            mode = "ci"
        elif row["update"] == "default":
            mode = "local"
        else:
            mode = row["update"]
        rows[(row["state"], mode)] = row
    expected = {(state, mode) for state in STATES for mode, _ in MODES}
    missing = expected - set(rows)
    if missing:
        raise RuntimeError(f"update-matrix.json is missing scenarios: {sorted(missing)}")
    return data, rows


def classify(row: dict) -> str:
    if row["exitCode"] != 0:
        return "fail"
    if row["snapshot"] in {"created", "updated", "deleted"}:
        return "write"
    return "warn"


def effect_key(row: dict) -> str:
    if row["exitCode"] == 0 and row["snapshot"] == "unchanged":
        return "warning"
    return row["snapshot"]


def cell(x: float, y: float, width: float, height: float, row: dict, strings: dict, compact: bool = False) -> list[str]:
    kind = classify(row)
    color = COLORS[kind]
    out = [rect(x, y, width, height, color["fill"], color["stroke"], 6, 1.2)]
    status_size = 10 if compact else 11
    effect_size = 9 if compact else 11
    status_y = y + (20 if compact else 23)
    effect_y = y + (39 if compact else 46)
    status = f"exit {row['exitCode']}"
    effect = strings["effects"][effect_key(row)]
    out.append(text(x + width / 2, status_y, status, status_size, color["text"], 700, MONO, "middle"))
    out.append(text(x + width / 2, effect_y, effect, effect_size, INK, 500, FONT, "middle"))
    return out


def legend(x: float, y: float, strings: dict, compact: bool = False) -> list[str]:
    entries = [
        ("write", strings["legend_write"]),
        ("warn", strings["legend_warn"]),
        ("fail", strings["legend_fail"]),
    ]
    out: list[str] = []
    cursor = x
    row_y = y
    for index, (kind, label) in enumerate(entries):
        if compact and index == 2:
            cursor = x
            row_y = y + 18
        color = COLORS[kind]
        out.append(rect(cursor, row_y, 12, 10, color["fill"], color["stroke"], 2, 1))
        out.append(text(cursor + 17, row_y + 10, label, 9 if compact else 10, MUTED))
        cursor += (17 + len(label) * (5.0 if compact else 5.5) + 16)
    return out


def svg_document(width: int, height: int, title: str, aria: str, body: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(aria)}">'
        f'<title>{esc(title)}</title>'
        + "".join(body)
        + "</svg>"
    )


def render_desktop(data: dict, rows: dict[tuple[str, str], dict], locale: str) -> str:
    strings = STRINGS[locale]
    width, height = 720, 410
    margin = 16
    label_w = 104
    col_w = 114
    top = 104
    header_h = 38
    row_h = 74
    out = [rect(0, 0, width, height, "#ffffff")]
    out.append(text(margin, 29, strings["title"], 19, INK, 700))
    out.append(text(margin, 51, strings["subtitle"].format(count=len(data["results"]), vitest=data["vitest"], react=data["react"]), 11, MUTED))
    out.extend(legend(margin, 66, strings))

    x0 = margin + label_w
    for index, (mode, _) in enumerate(MODES):
        x = x0 + index * col_w
        out.append(rect(x, top, col_w - 5, header_h, "#f8fafc", GRID, 6, 1))
        label = strings["modes"][mode]
        family = MONO if mode in {"new", "all", "none"} else FONT
        out.append(text(x + (col_w - 5) / 2, top + 24, label, 9 if family == MONO else 10, INK, 700, family, "middle"))

    for row_index, state in enumerate(STATES):
        y = top + header_h + 8 + row_index * row_h
        out.append(text(margin, y + 32, strings["states"][state], 12, INK, 700))
        out.append(text(margin, y + 50, state, 9, MUTED, 400, MONO))
        for col_index, (mode, _) in enumerate(MODES):
            x = x0 + col_index * col_w
            out.extend(cell(x, y, col_w - 5, row_h - 8, rows[(state, mode)], strings))

    footer_y = top + header_h + 8 + len(STATES) * row_h + 18
    out.append(f'<line x1="{margin}" y1="{footer_y - 16}" x2="{width - margin}" y2="{footer_y - 16}" stroke="{GRID}" stroke-width="1"/>')
    out.append(text(margin, footer_y + 4, strings["source"].format(date=data["generatedAt"][:10]), 10, MUTED))
    return svg_document(width, height, strings["title"], strings["aria"], out)


def render_mobile(data: dict, rows: dict[tuple[str, str], dict], locale: str) -> str:
    strings = STRINGS[locale]
    width, height = 360, 492
    margin = 10
    label_w = 94
    col_w = 80
    top = 118
    header_h = 34
    row_h = 58
    out = [rect(0, 0, width, height, "#ffffff")]
    out.append(text(margin, 26, strings["title"], 15, INK, 700))
    out.append(text(margin, 45, strings["subtitle"].format(count=len(data["results"]), vitest=data["vitest"], react=data["react"]), 9, MUTED))
    out.extend(legend(margin, 58, strings, compact=True))

    x0 = margin + label_w
    for index, state in enumerate(STATES):
        x = x0 + index * col_w
        out.append(rect(x, top, col_w - 4, header_h, "#f8fafc", GRID, 5, 1))
        out.append(text(x + (col_w - 4) / 2, top + 21, strings["states"][state], 9, INK, 700, FONT, "middle"))

    for row_index, (mode, _) in enumerate(MODES):
        y = top + header_h + 6 + row_index * row_h
        mode_label = strings["modes"][mode]
        family = MONO if mode in {"new", "all", "none"} else FONT
        out.append(text(margin, y + 24, mode_label, 8 if family == MONO else 9, INK, 700, family))
        out.append(text(margin, y + 40, "mode" if locale == "en" else "modo", 8, MUTED))
        for col_index, state in enumerate(STATES):
            x = x0 + col_index * col_w
            out.extend(cell(x, y, col_w - 4, row_h - 6, rows[(state, mode)], strings, compact=True))

    footer_y = top + header_h + 6 + len(MODES) * row_h + 15
    out.append(f'<line x1="{margin}" y1="{footer_y - 12}" x2="{width - margin}" y2="{footer_y - 12}" stroke="{GRID}" stroke-width="1"/>')
    out.append(text(margin, footer_y + 5, strings["source"].format(date=data["generatedAt"][:10]), 8, MUTED))
    return svg_document(width, height, strings["title"], strings["aria"], out)


def main() -> None:
    data, rows = load_matrix()
    outputs = {
        "vitest-update-matrix.svg": render_desktop(data, rows, "en"),
        "vitest-update-matrix.es.svg": render_desktop(data, rows, "es"),
        "vitest-update-matrix-mobile.svg": render_mobile(data, rows, "en"),
        "vitest-update-matrix-mobile.es.svg": render_mobile(data, rows, "es"),
    }
    for name, content in outputs.items():
        path = ARTIFACTS / name
        path.write_text(content + "\n", encoding="utf-8", newline="\n")
        print(f"wrote {path.relative_to(ROOT)} ({len(content.encode('utf-8'))} bytes)")


if __name__ == "__main__":
    main()
