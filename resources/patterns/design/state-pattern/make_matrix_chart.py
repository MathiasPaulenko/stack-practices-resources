"""Generate localized SVG views of the verified state/event matrix."""

from __future__ import annotations

import csv
import textwrap
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MATRIX_PATH = ROOT / "evidence" / "transition-matrix-python.txt"
CHART_DIR = ROOT / "evidence" / "charts"

COLORS = {
    "ink": "#172033",
    "muted": "#5f6b7a",
    "grid": "#dbe2ea",
    "panel": "#f8fafc",
    "valid": "#059669",
    "valid_bg": "#ecfdf5",
    "invalid": "#dc2626",
    "invalid_bg": "#fff7f7",
    "white": "#ffffff",
}

TEXT = {
    "en": {
        "title": "Verified transition matrix",
        "subtitle": "Every state/event pair was executed in Python, JavaScript, and Java. Four transitions are accepted; eight invalid events keep their original state and capture no side effect.",
        "source": "Source: evidence/transition-matrix-python.txt. The JavaScript and Java reports are byte-identical after line-ending normalization.",
        "rejected": "rejected",
        "effect_prefix": "effect",
        "no_effect": "no effect captured",
        "no_effect_short": "no effect",
        "terminal": "terminal",
    },
    "es": {
        "title": "Matriz de transiciones verificada",
        "subtitle": "Cada par estado/evento se ejecutó en Python, JavaScript y Java. Cuatro transiciones se aceptan; ocho eventos inválidos conservan el estado y no capturan efectos.",
        "source": "Fuente: evidence/transition-matrix-python.txt. Los informes de JavaScript y Java son byte-idénticos tras normalizar finales de línea.",
        "rejected": "rechazado",
        "effect_prefix": "efecto",
        "no_effect": "sin efecto capturado",
        "no_effect_short": "sin efecto",
        "terminal": "terminal",
    },
}

EFFECT_LABELS = {
    "en": {
        "Processing payment...": "process payment",
        "Order cancelled": "cancel order",
        "Shipping order...": "ship order",
        "Issuing refund...": "issue refund",
    },
    "es": {
        "Processing payment...": "procesar pago",
        "Order cancelled": "cancelar pedido",
        "Shipping order...": "enviar pedido",
        "Issuing refund...": "emitir reembolso",
    },
}

TERMINAL_STATES = {"shipped", "cancelled"}


def load_rows() -> list[dict[str, str]]:
    with MATRIX_PATH.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    if len(rows) != 12:
        raise ValueError(f"expected 12 matrix rows, got {len(rows)}")
    required = {"state", "event", "result", "state_after", "effect"}
    if set(rows[0]) != required:
        raise ValueError(f"unexpected matrix columns: {sorted(rows[0])}")
    return rows


def text(x: float, y: float, value: str, size: int = 14, color: str = COLORS["ink"], weight: int = 400, anchor: str = "start", family: str = "Inter, Segoe UI, Arial, sans-serif") -> str:
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" '
        f'font-weight="{weight}" text-anchor="{anchor}" font-family="{family}">{escape(value)}</text>'
    )


def rect(x: float, y: float, width: float, height: float, fill: str, rx: float = 0, stroke: str | None = None) -> str:
    stroke_attr = f' stroke="{stroke}" stroke-width="1.5"' if stroke else ""
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{width:.1f}" height="{height:.1f}" fill="{fill}" rx="{rx}"{stroke_attr}/>'


def svg_document(width: int, height: int, body: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">\n'
        f'<rect width="100%" height="100%" fill="white"/>\n'
        + "\n".join(body)
        + "\n</svg>\n"
    )


def add_header(parts: list[str], lang: str, width: int) -> float:
    mobile = width < 700
    title_size = 22 if mobile else 28
    subtitle_size = 12 if mobile else 14
    title_chars = max(24, int((width - 56) / (title_size * 0.54)))
    subtitle_chars = max(38, int((width - 56) / (subtitle_size * 0.55)))
    y = 38 if mobile else 44
    for line in textwrap.wrap(TEXT[lang]["title"], width=title_chars):
        parts.append(text(28, y, line, title_size, weight=700))
        y += title_size + 7
    y += 2
    for line in textwrap.wrap(TEXT[lang]["subtitle"], width=subtitle_chars):
        parts.append(text(28, y, line, subtitle_size, color=COLORS["muted"]))
        y += subtitle_size + 6
    return y + 4


def add_source(parts: list[str], lang: str, width: int, height: int) -> None:
    max_chars = max(48, int((width - 56) / 6.2))
    lines = textwrap.wrap(TEXT[lang]["source"], width=max_chars)
    y = height - 18 - (len(lines) - 1) * 14
    for line in lines:
        parts.append(text(28, y, line, 10.5, color=COLORS["muted"]))
        y += 14


def effect_label(row: dict[str, str], lang: str) -> str:
    return EFFECT_LABELS[lang].get(row["effect"], row["effect"])


def cell_lines(row: dict[str, str], lang: str) -> tuple[str, str, str, bool]:
    valid = not row["result"].startswith("error:")
    if valid:
        return (
            f"→ {row['state_after']}",
            f"state_after = {row['state_after']}",
            f"{TEXT[lang]['effect_prefix']}: {effect_label(row, lang)}",
            True,
        )
    return (
        f"× {TEXT[lang]['rejected']}",
        f"state_after = {row['state_after']}",
        TEXT[lang]["no_effect"],
        False,
    )


def state_label(state: str, lang: str) -> str:
    if state in TERMINAL_STATES:
        return f"{state} · {TEXT[lang]['terminal']}"
    return state


def desktop_chart(rows: list[dict[str, str]], lang: str) -> str:
    width, height = 960, 650
    parts: list[str] = []
    top = add_header(parts, lang, width) + 22
    x0 = 160
    col_w, gap_x = 235, 12
    row_h, gap_y = 106, 12
    events = ["pay", "ship", "cancel"]
    states = ["pending", "paid", "shipped", "cancelled"]
    by_pair = {(row["state"], row["event"]): row for row in rows}

    for index, event in enumerate(events):
        x = x0 + index * (col_w + gap_x) + col_w / 2
        parts.append(text(x, top - 12, event, 15, weight=700, anchor="middle", family="Consolas, monospace"))

    for row_index, state in enumerate(states):
        y = top + row_index * (row_h + gap_y)
        parts.append(text(34, y + 36, state, 15, weight=700, family="Consolas, monospace"))
        if state in TERMINAL_STATES:
            parts.append(text(34, y + 57, TEXT[lang]["terminal"], 11, color=COLORS["muted"]))
        for col_index, event in enumerate(events):
            row = by_pair[(state, event)]
            first, second, third, valid = cell_lines(row, lang)
            x = x0 + col_index * (col_w + gap_x)
            fill = COLORS["valid_bg"] if valid else COLORS["invalid_bg"]
            stroke = COLORS["valid"] if valid else COLORS["invalid"]
            accent = COLORS["valid"] if valid else COLORS["invalid"]
            parts.append(rect(x, y, col_w, row_h, fill, rx=10, stroke=stroke))
            parts.append(rect(x, y, 7, row_h, accent, rx=3))
            parts.append(text(x + 20, y + 30, first, 19, color=accent, weight=700, family="Consolas, monospace"))
            parts.append(text(x + 20, y + 57, second, 13, color=COLORS["ink"], family="Consolas, monospace"))
            parts.append(text(x + 20, y + 80, third, 13, color=COLORS["muted"]))

    add_source(parts, lang, width, height)
    return svg_document(width, height, parts)


def mobile_chart(rows: list[dict[str, str]], lang: str) -> str:
    width = 390
    parts: list[str] = []
    y = add_header(parts, lang, width) + 18
    by_pair = {(row["state"], row["event"]): row for row in rows}

    for state in ["pending", "paid", "shipped", "cancelled"]:
        parts.append(text(24, y, state_label(state, lang), 15, weight=700, family="Consolas, monospace"))
        y += 12
        for event in ["pay", "ship", "cancel"]:
            row = by_pair[(state, event)]
            first, _second, _third, valid = cell_lines(row, lang)
            accent = COLORS["valid"] if valid else COLORS["invalid"]
            fill = COLORS["valid_bg"] if valid else COLORS["invalid_bg"]
            y += 8
            parts.append(rect(22, y, 346, 48, fill, rx=8, stroke=accent))
            parts.append(text(36, y + 21, event, 12.5, weight=700, family="Consolas, monospace"))
            parts.append(text(90, y + 20, first, 14, color=accent, weight=700, family="Consolas, monospace"))
            outcome = effect_label(row, lang) if valid else TEXT[lang]["no_effect_short"]
            detail = f"state_after={row['state_after']} · {outcome}"
            parts.append(text(90, y + 38, detail, 10.5, color=COLORS["muted"], family="Consolas, monospace"))
            y += 48
        y += 14

    max_chars = max(48, int((width - 56) / 6.2))
    source_lines = textwrap.wrap(TEXT[lang]["source"], width=max_chars)
    height = int(y + 30 + len(source_lines) * 14)
    add_source(parts, lang, width, height)
    return svg_document(width, height, parts)


def write_charts() -> list[Path]:
    rows = load_rows()
    accepted = sum(not row["result"].startswith("error:") for row in rows)
    rejected = len(rows) - accepted
    if (accepted, rejected) != (4, 8):
        raise ValueError(f"expected 4 accepted and 8 rejected rows, got {accepted}/{rejected}")
    for row in rows:
        if row["result"].startswith("error:"):
            if row["state_after"] != row["state"] or row["effect"] != "-":
                raise ValueError(f"invalid transition violated its invariant: {row}")
        elif row["state_after"] != row["result"] or row["effect"] == "-":
            raise ValueError(f"valid transition is missing its destination or effect: {row}")

    CHART_DIR.mkdir(parents=True, exist_ok=True)
    written = []
    for lang, suffix in (("en", ""), ("es", ".es")):
        for mobile, mobile_suffix in ((False, ""), (True, "-mobile")):
            name = f"state-pattern-transition-matrix{mobile_suffix}{suffix}.svg"
            content = mobile_chart(rows, lang) if mobile else desktop_chart(rows, lang)
            path = CHART_DIR / name
            path.write_text(content, encoding="utf-8", newline="\n")
            written.append(path)
    return written


if __name__ == "__main__":
    for path in write_charts():
        print(path.relative_to(ROOT).as_posix())
