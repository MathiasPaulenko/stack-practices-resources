#!/usr/bin/env python3
"""Generate the RBAC evidence SVGs (access matrix heatmap and drift report).

Both charts are derived from the real companion data: rbac-matrix.example.csv,
actual-access.csv and sod-conflicts.csv, using validate_rbac_matrix.py logic.
"""

from __future__ import annotations

import argparse
import html
import sys
import textwrap
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from validate_rbac_matrix import load_conflicts, load_csv, matrix_key, roles_conflict  # noqa: E402

SYSTEMS = ["identity", "github", "grafana", "kubernetes", "postgres", "aws"]
ENVIRONMENTS = ["nonprod", "prod"]

ACCESS_COLORS = {
    "read": ("#dbeafe", "#2563eb"),
    "write": ("#fef3c7", "#d97706"),
    "approve": ("#ede9fe", "#7c3aed"),
    "manage": ("#ffedd5", "#ea580c"),
    "admin": ("#fee2e2", "#dc2626"),
}
ACCESS_LETTERS = {"read": "R", "write": "W", "approve": "P", "manage": "M", "admin": "D"}
ACCESS_WORDS = {"read": "read", "write": "write", "approve": "appr", "manage": "mng", "admin": "admin"}

MATRIX_TEXT = {
    "en": {
        "title": "The example matrix at a glance",
        "subtitle": "18 entitlements across 8 roles and 6 systems. Each system column splits into nonprod (left) and prod (right); color is the access level, empty cells are no grant.",
        "legend_levels": "R read · W write · P approve · M manage · D admin",
        "note_service": "deploy-bot is a service account (subject_type=service)",
        "note_exception": "contractor/github nonprod write expires 2027-03-31 (EX-2026-014)",
        "source": "Source: rbac-matrix.example.csv ({rows} rows) · generated {date}",
    },
    "es": {
        "title": "La matriz de ejemplo de un vistazo",
        "subtitle": "18 concesiones en 8 roles y 6 sistemas. Cada columna de sistema se divide en nonprod (izquierda) y prod (derecha); el color es el nivel de acceso y las celdas vacías son ausencia de concesión.",
        "legend_levels": "R read · W write · P approve · M manage · D admin",
        "note_service": "deploy-bot es una cuenta de servicio (subject_type=service)",
        "note_exception": "contractor/github nonprod write expira el 2027-03-31 (EX-2026-014)",
        "source": "Fuente: rbac-matrix.example.csv ({rows} filas) · generado {date}",
    },
}

DRIFT_TEXT = {
    "en": {
        "title": "What the access export actually shows",
        "subtitle": "The 12 grants in actual-access.csv, bar length is days since last use. Color is the validator verdict for each grant on 2026-12-08.",
        "ok": "in the matrix and in use",
        "unused": "unused-assignment warning",
        "sod": "separation-of-duties conflict",
        "fail": "unexpected grant / missing expiry",
        "source": "Source: actual-access.csv validated against rbac-matrix.example.csv + sod-conflicts.csv · generated {date}",
    },
    "es": {
        "title": "Lo que el export de acceso muestra en realidad",
        "subtitle": "Las 12 concesiones de actual-access.csv; la longitud de la barra son los días desde el último uso. El color es el veredicto del validador para cada concesión al 2026-12-08.",
        "ok": "en la matriz y en uso",
        "unused": "aviso de asignación sin uso",
        "sod": "conflicto de separación de funciones",
        "fail": "concesión inesperada / sin expiración",
        "source": "Fuente: actual-access.csv validado contra rbac-matrix.example.csv + sod-conflicts.csv · generado {date}",
    },
}

DRIFT_COLORS = {
    "ok": ("#dcfce7", "#16a34a"),
    "unused": ("#fef3c7", "#d97706"),
    "sod": ("#ede9fe", "#7c3aed"),
    "fail": ("#fee2e2", "#dc2626"),
}

SHORT_ROLE = {
    "release-approver": "rel-approver",
    "security-admin": "sec-admin",
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def matrix_lookup(rows: list[dict[str, str]]) -> dict[tuple[str, str, str], str]:
    lookup: dict[tuple[str, str, str], str] = {}
    for row in rows:
        lookup[(row["role_name"], row["system"], row["environment"])] = row["access_level"]
    return lookup


def role_order(rows: list[dict[str, str]]) -> list[str]:
    order: list[str] = []
    for row in rows:
        if row["role_name"] not in order:
            order.append(row["role_name"])
    return order


def render_matrix(rows: list[dict[str, str]], lang: str, mobile: bool) -> str:
    text = MATRIX_TEXT[lang]
    roles = role_order(rows)
    lookup = matrix_lookup(rows)
    today = date.today().isoformat()
    source = text["source"].format(rows=len(rows), date=today)

    if mobile:
        width, left, top, row_height = 390, 108, 208, 34
        group_width = (width - left - 14) / len(SYSTEMS)
        role_font, header_font, cell_font = 10, 8.6, 9
    else:
        width, left, top, row_height = 1120, 252, 148, 34
        group_width = (width - left - 24) / len(SYSTEMS)
        role_font, header_font, cell_font = 13, 11.5, 10.5

    bottom = 150 if mobile else 132
    height = top + len(roles) * row_height + bottom

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(text["title"])}</title>',
        f'<desc id="desc">{esc(text["subtitle"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="24" y="34" font-family="Inter,Arial,sans-serif" font-size="{16 if mobile else 20}" font-weight="700" fill="#172554">{esc(text["title"])}</text>',
    ]

    wrap_width = 56 if mobile else 200
    subtitle_lines = textwrap.wrap(text["subtitle"], width=wrap_width, break_long_words=False)
    for index, line in enumerate(filter(None, subtitle_lines)):
        parts.append(
            f'<text x="24" y="{58 + index * (14 if mobile else 17)}" font-family="Inter,Arial,sans-serif" '
            f'font-size="{10.5 if mobile else 13}" fill="#475569">{esc(line)}</text>'
        )

    # Column headers: system name plus nonprod/prod sublabels.
    for column, system in enumerate(SYSTEMS):
        group_x = left + column * group_width
        center_x = group_x + group_width / 2
        if mobile:
            parts.append(
                f'<text x="{center_x}" y="{top - 30}" transform="rotate(38 {center_x} {top - 30})" text-anchor="end" '
                f'font-family="Inter,Arial,sans-serif" font-size="{header_font}" font-weight="700" fill="#334155">{esc(system)}</text>'
            )
            for sub, env in enumerate(ENVIRONMENTS):
                sub_x = group_x + (sub + 0.5) * (group_width / 2)
                label = "np" if env == "nonprod" else "p"
                parts.append(
                    f'<text x="{sub_x}" y="{top - 8}" text-anchor="middle" font-family="Inter,Arial,sans-serif" '
                    f'font-size="7.5" fill="#94a3b8">{label}</text>'
                )
        else:
            parts.append(
                f'<text x="{center_x}" y="{top - 26}" text-anchor="middle" font-family="Inter,Arial,sans-serif" '
                f'font-size="{header_font}" font-weight="700" fill="#334155">{esc(system)}</text>'
            )
            for sub, env in enumerate(ENVIRONMENTS):
                sub_x = group_x + (sub + 0.5) * (group_width / 2)
                label = "nonprod" if env == "nonprod" else "prod"
                parts.append(
                    f'<text x="{sub_x}" y="{top - 10}" text-anchor="middle" font-family="Inter,Arial,sans-serif" '
                    f'font-size="9.5" fill="#94a3b8">{label}</text>'
                )

    # Rows.
    for row_index, role in enumerate(roles):
        y = top + row_index * row_height
        center_y = y + row_height * 0.68
        if row_index % 2 == 0:
            parts.append(f'<rect x="12" y="{y}" width="{width - 24}" height="{row_height}" rx="4" fill="#f8fafc"/>')
        label = SHORT_ROLE.get(role, role) if mobile else role
        parts.append(
            f'<text x="24" y="{center_y}" font-family="Inter,Arial,sans-serif" font-size="{role_font}" fill="#0f172a">{esc(label)}</text>'
        )

        for column, system in enumerate(SYSTEMS):
            group_x = left + column * group_width
            for sub, env in enumerate(ENVIRONMENTS):
                cell_x = group_x + sub * (group_width / 2)
                padding = 2.5 if mobile else 5
                cell_w = group_width / 2 - padding * 2
                level = lookup.get((role, system, env))
                if level:
                    fill, stroke = ACCESS_COLORS[level]
                    parts.append(
                        f'<rect x="{cell_x + padding}" y="{y + 4}" width="{cell_w}" height="{row_height - 8}" rx="4" '
                        f'fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
                    )
                    caption = ACCESS_LETTERS[level] if mobile else ACCESS_WORDS[level]
                    parts.append(
                        f'<text x="{cell_x + group_width / 4}" y="{center_y}" text-anchor="middle" font-family="Inter,Arial,sans-serif" '
                        f'font-size="{cell_font}" font-weight="700" fill="#0f172a">{esc(caption)}</text>'
                    )
                else:
                    parts.append(
                        f'<circle cx="{cell_x + group_width / 4}" cy="{y + row_height / 2}" r="{1.6 if mobile else 2.2}" fill="#cbd5e1"/>'
                    )

    legend_y = top + len(roles) * row_height + 30
    levels = ("read", "write", "approve", "manage", "admin")
    if mobile:
        positions = [(24, legend_y), (124, legend_y), (238, legend_y), (24, legend_y + 22), (124, legend_y + 22)]
    else:
        positions = [(24 + index * 100, legend_y) for index in range(5)]
    for level, (lx, ly) in zip(levels, positions):
        fill, stroke = ACCESS_COLORS[level]
        parts.append(f'<rect x="{lx}" y="{ly - 13}" width="14" height="14" rx="3" fill="{fill}" stroke="{stroke}"/>')
        caption = f"{ACCESS_LETTERS[level]} {level}" if mobile else level
        parts.append(
            f'<text x="{lx + 20}" y="{ly}" font-family="Inter,Arial,sans-serif" '
            f'font-size="{10 if mobile else 12}" fill="#475569">{esc(caption)}</text>'
        )

    note_y = legend_y + (50 if mobile else 26)
    for offset, note in enumerate((text["note_service"], text["note_exception"])):
        parts.append(
            f'<text x="24" y="{note_y + offset * (14 if mobile else 16)}" font-family="Inter,Arial,sans-serif" '
            f'font-size="{9.5 if mobile else 11.5}" fill="#64748b">{esc(note)}</text>'
        )

    source_y = note_y + 2 * (14 if mobile else 16) + 8
    if mobile:
        for index, line in enumerate(filter(None, textwrap.wrap(source, width=64, break_long_words=False))):
            parts.append(
                f'<text x="24" y="{source_y + index * 12}" font-family="Inter,Arial,sans-serif" font-size="8.5" fill="#94a3b8">{esc(line)}</text>'
            )
    else:
        parts.append(
            f'<text x="24" y="{source_y}" font-family="Inter,Arial,sans-serif" font-size="11" fill="#94a3b8">{esc(source)}</text>'
        )

    parts.append('</svg>')
    return "\n".join(parts) + "\n"


def classify_grants(
    matrix_rows: list[dict[str, str]],
    actual_rows: list[dict[str, str]],
    conflicts: list[tuple[str, str, str]],
) -> dict[int, str]:
    """Replicate the validator verdicts per actual-access row index."""
    expected = {matrix_key(row) for row in matrix_rows}
    roles_by_user: dict[str, set[str]] = {}
    for row in actual_rows:
        roles_by_user.setdefault(row.get("user", "unknown"), set()).add(row["role_name"])

    sod_users: set[str] = set()
    for user, roles in roles_by_user.items():
        role_list = sorted(roles)
        for index, role_a in enumerate(role_list):
            for role_b in role_list[index + 1 :]:
                if roles_conflict(role_a, role_b, conflicts):
                    sod_users.add(user)

    verdicts: dict[int, str] = {}
    for index, row in enumerate(actual_rows):
        fail = matrix_key(row) not in expected
        if row.get("role_name") == "contractor" and not row.get("expires_at"):
            fail = True
        try:
            idle = int(row.get("last_used_days", "0") or "0")
        except ValueError:
            idle = 0
        if fail:
            verdicts[index] = "fail"
        elif row.get("user") in sod_users:
            verdicts[index] = "sod"
        elif idle > 90:
            verdicts[index] = "unused"
        else:
            verdicts[index] = "ok"
    return verdicts


def render_drift(
    matrix_rows: list[dict[str, str]],
    actual_rows: list[dict[str, str]],
    conflicts: list[tuple[str, str, str]],
    lang: str,
    mobile: bool,
) -> str:
    text = DRIFT_TEXT[lang]
    verdicts = classify_grants(matrix_rows, actual_rows, conflicts)
    today = date.today().isoformat()
    source = text["source"].format(date=today)

    order = sorted(range(len(actual_rows)), key=lambda i: -int(actual_rows[i].get("last_used_days", "0") or "0"))
    rows = [actual_rows[i] for i in order]
    status = [verdicts[i] for i in order]
    max_days = max(int(row.get("last_used_days", "0") or "0") for row in rows)

    if mobile:
        width, label_w, top, row_height = 390, 150, 132, 42
        bar_area = width - label_w - 78
        user_font, sub_font, value_font = 10.5, 8.5, 9
    else:
        width, label_w, top, row_height = 1120, 330, 128, 34
        bar_area = width - label_w - 150
        user_font, sub_font, value_font = 13, 10.5, 11

    bottom = 128 if mobile else 108
    height = top + len(rows) * row_height + bottom

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(text["title"])}</title>',
        f'<desc id="desc">{esc(text["subtitle"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="24" y="34" font-family="Inter,Arial,sans-serif" font-size="{16 if mobile else 20}" font-weight="700" fill="#172554">{esc(text["title"])}</text>',
    ]

    wrap_width = 58 if mobile else 200
    subtitle_lines = textwrap.wrap(text["subtitle"], width=wrap_width, break_long_words=False)
    for index, line in enumerate(filter(None, subtitle_lines)):
        parts.append(
            f'<text x="24" y="{58 + index * (14 if mobile else 17)}" font-family="Inter,Arial,sans-serif" '
            f'font-size="{10.5 if mobile else 13}" fill="#475569">{esc(line)}</text>'
        )

    for row_index, (row, verdict) in enumerate(zip(rows, status)):
        y = top + row_index * row_height
        if row_index % 2 == 0:
            parts.append(f'<rect x="12" y="{y}" width="{width - 24}" height="{row_height}" rx="4" fill="#f8fafc"/>')

        user = row.get("user", "unknown")
        detail = f"{row['role_name']}/{row['system']}/{row['environment']}/{row['access_level']}"
        days = int(row.get("last_used_days", "0") or "0")
        fill, stroke = DRIFT_COLORS[verdict]

        if mobile:
            parts.append(
                f'<text x="24" y="{y + 15}" font-family="Inter,Arial,sans-serif" font-size="{user_font}" font-weight="700" fill="#0f172a">{esc(user)}</text>'
            )
            parts.append(
                f'<text x="24" y="{y + 30}" font-family="Inter,Arial,sans-serif" font-size="{sub_font}" fill="#64748b">{esc(detail)}</text>'
            )
            bar_y = y + 8
            bar_h = row_height - 16
        else:
            parts.append(
                f'<text x="24" y="{y + row_height * 0.68}" font-family="Inter,Arial,sans-serif" font-size="{user_font}" fill="#0f172a">'
                f'{esc(user)}</text>'
            )
            parts.append(
                f'<text x="{24 + user_font * len(user) * 0.62 + 14}" y="{y + row_height * 0.68}" font-family="Inter,Arial,sans-serif" '
                f'font-size="{sub_font}" fill="#64748b">{esc(detail)}</text>'
            )
            bar_y = y + 5
            bar_h = row_height - 10

        bar_len = max(4, (days / max_days) * bar_area)
        bar_x = label_w + (24 if mobile else 0)
        parts.append(
            f'<rect x="{bar_x}" y="{bar_y}" width="{bar_len}" height="{bar_h}" rx="4" fill="{fill}" stroke="{stroke}" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{bar_x + bar_len + 8}" y="{y + row_height * 0.68 if not mobile else bar_y + bar_h / 2 + 3.5}" font-family="Inter,Arial,sans-serif" '
            f'font-size="{value_font}" font-weight="700" fill="#0f172a">{days}d</text>'
        )

    legend_y = top + len(rows) * row_height + 28
    legend_items = [
        ("ok", text["ok"]),
        ("unused", text["unused"]),
        ("sod", text["sod"]),
        ("fail", text["fail"]),
    ]
    if mobile:
        positions = [(24, legend_y), (24, legend_y + 20), (196, legend_y), (196, legend_y + 20)]
        for (key, label), (lx, ly) in zip(legend_items, positions):
            fill, stroke = DRIFT_COLORS[key]
            parts.append(f'<rect x="{lx}" y="{ly - 12}" width="14" height="14" rx="3" fill="{fill}" stroke="{stroke}"/>')
            parts.append(
                f'<text x="{lx + 20}" y="{ly}" font-family="Inter,Arial,sans-serif" font-size="9.5" fill="#475569">{esc(label)}</text>'
            )
        source_y = legend_y + 48
    else:
        x_cursor = 24
        for key, label in legend_items:
            fill, stroke = DRIFT_COLORS[key]
            parts.append(f'<rect x="{x_cursor}" y="{legend_y - 13}" width="14" height="14" rx="3" fill="{fill}" stroke="{stroke}"/>')
            parts.append(
                f'<text x="{x_cursor + 20}" y="{legend_y}" font-family="Inter,Arial,sans-serif" font-size="12" fill="#475569">{esc(label)}</text>'
            )
            x_cursor += 96 + len(label) * 6.4
        source_y = legend_y + 30

    if mobile:
        source_lines = textwrap.wrap(source, width=64, break_long_words=False)
        for index, line in enumerate(filter(None, source_lines)):
            parts.append(
                f'<text x="24" y="{source_y + index * 12}" font-family="Inter,Arial,sans-serif" font-size="8.5" fill="#94a3b8">{esc(line)}</text>'
            )
    else:
        parts.append(
            f'<text x="24" y="{source_y}" font-family="Inter,Arial,sans-serif" font-size="11" fill="#94a3b8">{esc(source)}</text>'
        )
    parts.append('</svg>')
    return "\n".join(parts) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    base_dir = Path(__file__).parent
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    _, matrix_rows = load_csv(base_dir / "rbac-matrix.example.csv")
    _, actual_rows = load_csv(base_dir / "actual-access.csv")
    conflicts = load_conflicts(base_dir / "sod-conflicts.csv")

    for lang, suffix in (("en", ""), ("es", ".es")):
        for mobile, mobile_suffix in ((False, ""), (True, "-mobile")):
            name = f"rbac-access-matrix{mobile_suffix}{suffix}.svg"
            (output_dir / name).write_text(render_matrix(matrix_rows, lang, mobile), encoding="utf-8")
            print(f"wrote {name}")
            name = f"rbac-access-drift{mobile_suffix}{suffix}.svg"
            (output_dir / name).write_text(render_drift(matrix_rows, actual_rows, conflicts, lang, mobile), encoding="utf-8")
            print(f"wrote {name}")


if __name__ == "__main__":
    main()
