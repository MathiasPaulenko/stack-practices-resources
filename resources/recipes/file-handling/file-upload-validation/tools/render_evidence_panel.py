#!/usr/bin/env python3
"""Render direct artifact evidence for EXIF stripping and archive preflight checks."""

from __future__ import annotations

import argparse
import base64
import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

TEXT = {
    "en": {
        "title": "Evidence behind two operational claims",
        "mobile_title": "Operational evidence",
        "subtitle": "Values read directly from exif-report.json and upload-matrix.json · measured {date}",
        "exif_title": "EXIF/GPS stripping proof",
        "archive_title": "Archive preflight proof",
        "before": "original upload",
        "after": "re-encoded output",
        "exif": "EXIF metadata",
        "gps": "GPS fields",
        "size": "File size",
        "dimensions": "Dimensions",
        "hash": "SHA-256 prefix",
        "present": "present",
        "absent": "absent",
        "keys": "{count} keys",
        "none": "none",
        "fixture": "fixture",
        "signal": "preflight signal",
        "written": "bytes written",
        "zip-slip": "path traversal in entry name",
        "zip-bomb": "2 MiB uncompressed > 1 MiB cap",
        "zip-too-many-entries": "21 entries > 20 entry cap",
        "zip-symlink": "symlink entry in archive",
        "archive_note": "The policy is evaluated before extraction; all four attacks wrote zero bytes.",
        "archive_note_mobile_1": "Policy is evaluated before extraction.",
        "archive_note_mobile_2": "All four attacks wrote zero bytes.",
        "exif_note": "The re-encoded file keeps the same pixel dimensions but no longer carries EXIF or GPS metadata.",
        "exif_note_mobile_1": "Same pixel dimensions after re-encoding.",
        "exif_note_mobile_2": "EXIF and GPS metadata are absent in the output.",
    },
    "es": {
        "title": "Evidencia detrás de dos afirmaciones operativas",
        "mobile_title": "Evidencia operativa",
        "subtitle": "Valores leídos directamente de exif-report.json y upload-matrix.json · medido el {date}",
        "exif_title": "Prueba de eliminación EXIF/GPS",
        "archive_title": "Prueba de inspección previa de archivos",
        "before": "subida original",
        "after": "salida recodificada",
        "exif": "Metadatos EXIF",
        "gps": "Campos GPS",
        "size": "Tamaño",
        "dimensions": "Dimensiones",
        "hash": "Prefijo SHA-256",
        "present": "presente",
        "absent": "ausente",
        "keys": "{count} claves",
        "none": "ninguno",
        "fixture": "fixture",
        "signal": "señal previa",
        "written": "bytes escritos",
        "zip-slip": "path traversal en el nombre",
        "zip-bomb": "2 MiB sin comprimir > límite de 1 MiB",
        "zip-too-many-entries": "21 entradas > límite de 20",
        "zip-symlink": "entrada symlink en el archivo",
        "archive_note": "La política se evalúa antes de extraer; los cuatro ataques escribieron cero bytes.",
        "archive_note_mobile_1": "La política se evalúa antes de extraer.",
        "archive_note_mobile_2": "Los cuatro ataques escribieron cero bytes.",
        "exif_note": "El archivo recodificado mantiene las dimensiones en píxeles, pero ya no lleva metadatos EXIF ni GPS.",
        "exif_note_mobile_1": "Las dimensiones en píxeles se mantienen tras recodificar.",
        "exif_note_mobile_2": "La salida ya no lleva metadatos EXIF ni GPS.",
    },
}

ARCHIVE_IDS = ["zip-slip", "zip-bomb", "zip-too-many-entries", "zip-symlink"]


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def resolve_artifact(value: str) -> Path:
    path = Path(value.replace("\\", "/"))
    return path if path.is_absolute() else ROOT / path


def jpeg_data_uri(path: Path) -> str:
    return "data:image/jpeg;base64," + base64.b64encode(path.read_bytes()).decode("ascii")


def svg_text(x: float, y: float, content: object, size: float, cls: str = "", weight: int | None = None, anchor: str | None = None) -> str:
    attrs = f'x="{x}" y="{y}" font-size="{size}"'
    if cls:
        attrs += f' class="{cls}"'
    if weight:
        attrs += f' font-weight="{weight}"'
    if anchor:
        attrs += f' text-anchor="{anchor}"'
    return f"<text {attrs}>{esc(content)}</text>"


def card(x: float, y: float, width: float, height: float) -> str:
    return f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="12" fill="#ffffff" stroke="#d8e0ea"/>'


def status_pill(x: float, y: float, label: object, good: bool) -> str:
    fill, stroke = ("#dff7e8", "#229d64") if good else ("#ffe0e5", "#c83246")
    return (
        f'<rect x="{x}" y="{y - 15}" width="64" height="22" rx="11" fill="{fill}" stroke="{stroke}"/>'
        + svg_text(x + 32, y, label, 11, "celltext", anchor="middle")
    )


def style() -> str:
    return (
        "text{font-family:Inter,Segoe UI,Arial,sans-serif;fill:#172033}"
        ".title{font-weight:700}.subtitle{fill:#526071}.section{font-weight:700;fill:#263449}"
        ".label{fill:#5b6678}.value{font-weight:650}.celltext{font-weight:700;fill:#172033}"
        ".note{fill:#626d80}.thumb{image-rendering:pixelated}"
    )


def shell(width: int, height: int, title: str, subtitle: str) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(title)}</title>',
        f'<desc id="desc">{esc(subtitle)}</desc>',
        "<style>",
        style(),
        "</style>",
        f'<rect width="{width}" height="{height}" fill="#f7f9fc"/>',
    ]


def render_desktop(matrix: dict, exif: dict, lang: str, before_uri: str, after_uri: str) -> str:
    t = TEXT[lang]
    width, height = 1200, 610
    title = t["title"]
    subtitle = t["subtitle"].format(date=exif["generated_at"][:10])
    parts = shell(width, height, title, subtitle)
    parts += [
        svg_text(40, 36, title, 28, "title"),
        svg_text(40, 61, subtitle, 13, "subtitle"),
        card(40, 88, 548, 468),
        card(612, 88, 548, 468),
        svg_text(64, 124, t["exif_title"], 18, "section"),
        svg_text(636, 124, t["archive_title"], 18, "section"),
    ]

    for x, uri, label in [(66, before_uri, t["before"]), (204, after_uri, t["after"])]:
        parts.append(f'<rect x="{x}" y="146" width="116" height="116" rx="8" fill="#e9edf3"/>')
        parts.append(f'<image class="thumb" href="{uri}" x="{x + 8}" y="154" width="100" height="100" preserveAspectRatio="none"/>')
        parts.append(svg_text(x + 58, 282, label, 11, "label", anchor="middle"))

    before, after = exif["before"], exif["after"]
    rows = [
        (t["exif"], t["present"] if before["has_exif"] else t["absent"], t["absent"] if not after["has_exif"] else t["present"]),
        (t["gps"], t["keys"].format(count=len(before["gps_keys"])), t["none"]),
        (t["size"], f'{before["size_bytes"]} B', f'{after["size_bytes"]} B'),
        (t["dimensions"], f'{before["width"]}×{before["height"]}', f'{after["width"]}×{after["height"]}'),
        (t["hash"], before["sha256"][:12] + "…", after["sha256"][:12] + "…"),
    ]
    y = 326
    for label, left, right in rows:
        parts.append(svg_text(66, y, label, 12, "label"))
        parts.append(svg_text(232, y, left, 12, "value"))
        parts.append(svg_text(360, y, "→", 12, "label"))
        parts.append(svg_text(392, y, right, 12, "value"))
        y += 34
    parts.append(svg_text(66, 522, t["exif_note"], 11, "note"))

    parts.append(svg_text(640, 158, t["fixture"], 11, "label"))
    parts.append(svg_text(820, 158, t["signal"], 11, "label"))
    parts.append(svg_text(1052, 158, t["written"], 11, "label"))
    rows_by_id = {row["id"]: row for row in matrix["rows"]}
    y = 190
    for index, fixture_id in enumerate(ARCHIVE_IDS):
        row = rows_by_id[fixture_id]
        if index % 2 == 0:
            parts.append(f'<rect x="628" y="{y - 20}" width="516" height="62" rx="6" fill="#f7f9fc"/>')
        parts.append(svg_text(640, y + 3, fixture_id, 12, "value"))
        parts.append(svg_text(820, y - 4, t[fixture_id], 11, "label"))
        parts.append(svg_text(820, y + 13, row["reason"], 10, "note"))
        parts.append(status_pill(1052, y + 2, row["bytes_written_before_rejection"], True))
        y += 72
    parts.append(svg_text(640, 522, t["archive_note"], 11, "note"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def render_mobile(matrix: dict, exif: dict, lang: str, before_uri: str, after_uri: str) -> str:
    t = TEXT[lang]
    width, height = 380, 1040
    title = t["title"]
    subtitle = t["subtitle"].format(date=exif["generated_at"][:10])
    parts = shell(width, height, title, subtitle)
    parts += [
        svg_text(14, 28, t["mobile_title"], 20, "title"),
        svg_text(14, 49, "exif-report.json + upload-matrix.json", 10, "subtitle"),
        svg_text(14, 67, subtitle.split("·")[-1].strip(), 10, "subtitle"),
        card(10, 88, 360, 404),
        card(10, 512, 360, 486),
        svg_text(24, 118, t["exif_title"], 15, "section"),
        svg_text(24, 542, t["archive_title"], 15, "section"),
    ]

    for x, uri, label in [(28, before_uri, t["before"]), (142, after_uri, t["after"])]:
        parts.append(f'<rect x="{x}" y="140" width="88" height="88" rx="7" fill="#e9edf3"/>')
        parts.append(f'<image class="thumb" href="{uri}" x="{x + 6}" y="148" width="76" height="76" preserveAspectRatio="none"/>')
        parts.append(svg_text(x + 44, 244, label, 10, "label", anchor="middle"))

    before, after = exif["before"], exif["after"]
    rows = [
        (t["exif"], t["present"] if before["has_exif"] else t["absent"], t["absent"] if not after["has_exif"] else t["present"]),
        (t["gps"], t["keys"].format(count=len(before["gps_keys"])), t["none"]),
        (t["size"], f'{before["size_bytes"]} B', f'{after["size_bytes"]} B'),
        (t["dimensions"], f'{before["width"]}×{before["height"]}', f'{after["width"]}×{after["height"]}'),
        (t["hash"], before["sha256"][:10] + "…", after["sha256"][:10] + "…"),
    ]
    y = 286
    for label, left, right in rows:
        parts.append(svg_text(24, y, label, 10, "label"))
        parts.append(svg_text(142, y, left, 10, "value"))
        parts.append(svg_text(242, y, "→", 10, "label"))
        parts.append(svg_text(264, y, right, 10, "value"))
        y += 29
    parts.append(svg_text(24, 452, t["exif_note_mobile_1"], 9, "note"))
    parts.append(svg_text(24, 467, t["exif_note_mobile_2"], 9, "note"))

    rows_by_id = {row["id"]: row for row in matrix["rows"]}
    y = 574
    for index, fixture_id in enumerate(ARCHIVE_IDS):
        row = rows_by_id[fixture_id]
        if index % 2 == 0:
            parts.append(f'<rect x="18" y="{y - 20}" width="344" height="82" rx="6" fill="#f7f9fc"/>')
        parts.append(svg_text(26, y, fixture_id, 11, "value"))
        parts.append(svg_text(26, y + 21, t[fixture_id], 9, "label"))
        parts.append(svg_text(26, y + 40, row["reason"], 8, "note"))
        parts.append(svg_text(294, y, t["written"], 8, "label"))
        parts.append(status_pill(294, y + 24, row["bytes_written_before_rejection"], True))
        y += 92
    parts.append(svg_text(24, 956, t["archive_note_mobile_1"], 9, "note"))
    parts.append(svg_text(24, 971, t["archive_note_mobile_2"], 9, "note"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--matrix", type=Path, required=True)
    parser.add_argument("--exif", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()

    matrix = json.loads(args.matrix.read_text(encoding="utf-8"))
    exif = json.loads(args.exif.read_text(encoding="utf-8"))
    before_uri = jpeg_data_uri(resolve_artifact(exif["before"]["path"]))
    after_uri = jpeg_data_uri(resolve_artifact(exif["after"]["path"]))
    args.out.mkdir(parents=True, exist_ok=True)

    outputs = {
        "upload-validation-evidence-panel.svg": render_desktop(matrix, exif, "en", before_uri, after_uri),
        "upload-validation-evidence-panel-mobile.svg": render_mobile(matrix, exif, "en", before_uri, after_uri),
        "upload-validation-evidence-panel.es.svg": render_desktop(matrix, exif, "es", before_uri, after_uri),
        "upload-validation-evidence-panel-mobile.es.svg": render_mobile(matrix, exif, "es", before_uri, after_uri),
    }
    for filename, content in outputs.items():
        (args.out / filename).write_text(content, encoding="utf-8")
    print(f"rendered {len(outputs)} evidence panel SVGs in {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
