#!/usr/bin/env python3
"""Generate the reversibility-stage diagrams used by the decommissioning page."""

from __future__ import annotations

import argparse
from pathlib import Path
from xml.sax.saxutils import escape

FONT = "Inter, Arial, sans-serif"
INK = "#172033"
MUTED = "#5d6b82"
LINE = "#d8e0ea"
GREEN = "#e8f5ee"
GREEN_EDGE = "#2f8f5b"
AMBER = "#fff4d6"
AMBER_EDGE = "#b7791f"
RED = "#fbeeee"
RED_EDGE = "#b42323"
BG = "#ffffff"

COPY = {
    "en": {
        "title": "Reversible shutdown comes before irreversible deletion",
        "subtitle": "Advance only when the evidence gate under the stage is true",
        "stages": [
            ("Operating", "normal traffic", "baseline captured"),
            ("Read-only", "writes denied", "write test passes"),
            ("Access disabled", "access denied", "rollback drill passes"),
            ("Powered off", "compute stopped", "window complete"),
            ("Destroyed", "resources deleted", "scan passes + sign-off"),
        ],
        "reversible": "reversible while the rollback bundle exists",
        "irreversible": "point of no return",
        "note": "Do not treat powered off as proof: it is still reversible. The evidence gate for destruction is the completed observation window, the residual scan, and the signed exception register.",
    },
    "es": {
        "title": "El apagado reversible va antes del borrado irreversible",
        "subtitle": "Avanza solo cuando la puerta de evidencia bajo la etapa es verdadera",
        "stages": [
            ("Operando", "tráfico normal", "línea base capturada"),
            ("Solo lectura", "escrituras denegadas", "prueba de escritura superada"),
            ("Acceso desactivado", "acceso denegado", "rollback ensayado"),
            ("Apagado", "compute detenido", "ventana completa"),
            ("Destruido", "recursos eliminados", "scan limpio + sign-off"),
        ],
        "reversible": "reversible mientras exista el paquete de rollback",
        "irreversible": "punto de no retorno",
        "note": "No trates «apagado» como prueba: sigue siendo reversible. La puerta para destruir es la ventana de observación completa, el scan de residuos y el registro de excepciones firmado.",
    },
}


def text(x: int, y: int, value: str, size: int = 12, weight: int = 500, fill: str = INK, anchor: str = "start") -> str:
    return (
        f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" '
        f'font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(value)}</text>'
    )


def wrap_note(note: str, width: int, char_limit: int | None = None) -> list[str]:
    words = note.split()
    lines: list[str] = []
    current = ""
    limit = char_limit or max(28, width // 7)
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) > limit and current:
            lines.append(current)
            current = word
        else:
            current = candidate
    if current:
        lines.append(current)
    return lines


def render(lang: str, mobile: bool) -> str:
    copy = COPY[lang]
    width = 340 if mobile else 920
    height = 730 if mobile else 360
    box_w = 286 if mobile else 156
    box_h = 72 if mobile else 112
    gap = 20 if mobile else 22
    start_x = 27 if mobile else 30
    start_y = 128 if mobile else 104

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        f'<rect width="{width}" height="{height}" fill="{BG}"/>',
    ]
    if mobile:
        title_lines = wrap_note(copy["title"], width - 60, 36)
        for offset, line in enumerate(title_lines[:2]):
            parts.append(text(22, 34 + offset * 22, line, 18, 800))
        subtitle_lines = wrap_note(copy["subtitle"], width - 44, 38)
        for offset, line in enumerate(subtitle_lines[:2]):
            parts.append(text(22, 80 + offset * 16, line, 12, 400, MUTED))
    else:
        parts.append(text(30, 40, copy["title"], 23, 800))
        parts.append(text(30, 64, copy["subtitle"], 13, 400, MUTED))

    for index, (name, state, gate) in enumerate(copy["stages"]):
        x = start_x if mobile else start_x + index * (box_w + gap)
        y = start_y + index * (box_h + 20) if mobile else start_y
        if index == 4:
            fill, edge = RED, RED_EDGE
        elif index == 3:
            fill, edge = AMBER, AMBER_EDGE
        else:
            fill, edge = GREEN, GREEN_EDGE
        parts.append(f'<rect x="{x}" y="{y}" width="{box_w}" height="{box_h}" rx="10" fill="{fill}" stroke="{edge}" stroke-width="1.5"/>')
        parts.append(text(x + 14, y + 25, name, 14, 800))
        parts.append(text(x + 14, y + 45, state, 12 if mobile else 11, 600, MUTED))
        parts.append(text(x + 14, y + 66, gate, 11 if mobile else 10, 650, edge))
        if index < 4:
            if mobile:
                cx = x + box_w / 2
                parts.append(f'<line x1="{cx}" y1="{y + box_h + 3}" x2="{cx}" y2="{y + box_h + 20}" stroke="{MUTED}" stroke-width="1.5"/>')
                parts.append(f'<path d="M{cx - 4},{y + box_h + 16} L{cx},{y + box_h + 22} L{cx + 4},{y + box_h + 16} z" fill="{MUTED}"/>')
            else:
                x1 = x + box_w + 3
                x2 = x + box_w + gap - 3
                cy = y + box_h / 2
                parts.append(f'<line x1="{x1}" y1="{cy}" x2="{x2}" y2="{cy}" stroke="{MUTED}" stroke-width="1.5"/>')
                parts.append(f'<path d="M{x2 - 5},{cy - 4} L{x2 + 1},{cy} L{x2 - 5},{cy + 4} z" fill="{MUTED}"/>')

    if mobile:
        parts.append(f'<rect x="27" y="594" width="286" height="26" rx="7" fill="{GREEN}"/>')
        parts.append(text(170, 612, copy["reversible"], 11, 750, GREEN_EDGE, "middle"))
        parts.append(f'<rect x="27" y="626" width="286" height="26" rx="7" fill="{RED}"/>')
        parts.append(text(170, 644, copy["irreversible"], 11, 750, RED_EDGE, "middle"))
    else:
        parts.append(f'<rect x="30" y="252" width="600" height="42" rx="8" fill="{GREEN}"/>')
        parts.append(text(44, 278, copy["reversible"], 12, 750, GREEN_EDGE))
        parts.append(f'<rect x="650" y="252" width="240" height="42" rx="8" fill="{RED}"/>')
        parts.append(text(770, 278, copy["irreversible"], 12, 750, RED_EDGE, "middle"))

    note_y = 668 if mobile else 326
    for offset, line in enumerate(wrap_note(copy["note"], width - 44 if mobile else width - 60)):
        if mobile and note_y + offset * 13 > 724:
            break
        parts.append(text(22 if mobile else 30, note_y + offset * (14 if mobile else 15), line, 10 if mobile else 11, 400, MUTED))

    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=Path("assets"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for lang in ("en", "es"):
        for mobile in (False, True):
            suffix = "-mobile" if mobile else ""
            path = args.out / f"reversibility-{lang}{suffix}.svg"
            path.write_text(render(lang, mobile), encoding="utf-8")
            print(path.as_posix())


if __name__ == "__main__":
    main()
