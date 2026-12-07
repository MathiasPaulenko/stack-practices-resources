"""Build the replay-loop diagram (desktop/mobile, EN/ES) for the DLQ recipe.

Unlike the evidence matrix, this diagram is an operational model, not measured
output. It maps the cycle a dead-lettered message travels and marks the three
points where a replay re-poisons the flow.
"""
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

FONT = "Inter,Arial,sans-serif"
BG = "#0f172a"
CARD = "#1e293b"
STROKE = "#334155"
TEXT = "#f8fafc"
MUTED = "#94a3b8"
SOFT = "#cbd5e1"
ACCENT = "#93c5fd"
GREEN = "#22c55e"
AMBER = "#f59e0b"
RED = "#fb7185"
SLATE = "#64748b"

T = {
    "title": "The replay loop — and where poison re-enters",
    "subtitle": "The operational cycle after a message lands in the DLQ · red marks re-poisoning points",
    "n1": "Poison message",
    "n1s": "no retry can fix it",
    "n2": "Retries exhausted",
    "n2s": "maxReceiveCount · delivery-limit\nor the client retry budget",
    "n3": "DLQ",
    "n3s": "payload + death metadata",
    "n4": "Triage",
    "n4s": "read x-death, error.type, delivery count",
    "n5": "Decision",
    "n5s": "three exits, one is safe",
    "loop": "requeued unfixed: it dies again",
    "exit_a": "Exit 1 · Fix, then replay",
    "exit_a1": "repair the payload or the consumer",
    "exit_a2": "validate against the current schema",
    "exit_a3": "controlled republish at low rate",
    "exit_b": "Exit 2 · Discard",
    "exit_b1": "unfixable or obsolete poison",
    "exit_b2": "keep the evidence, close the incident",
    "exit_b3": "never replay it",
    "exit_c": "Exit 3 · Requeue unchanged",
    "exit_c1": "valid only for transient failures",
    "exit_c2": "with a poison message this is the loop",
    "exit_c3": "back into the DLQ",
    "w1": "1 · Replay without fixing the cause",
    "w1s": "same failure, second death — the DLQ grows but nothing was learned",
    "w2": "2 · Mass replay without a rate limit",
    "w2s": "the fix becomes the second incident",
    "w3": "3 · Replay to the wrong queue or topic",
    "w3s": "duplicates for consumers or silent loss",
    "replay_note": "replay appends a new message — it never rewinds history",
    "legend": "Source: replay decision model of the dead-letter-queue recipe · green=safe exit, slate=terminal exit, red=re-poisoning risk",
}

ES = {
    "title": "El ciclo de replay — y dónde vuelve el veneno",
    "subtitle": "El ciclo operativo después de que un mensaje cae en la DLQ · rojo marca puntos de re-envenenamiento",
    "n1": "Mensaje tóxico",
    "n1s": "ningún retry lo arregla",
    "n2": "Retries agotados",
    "n2s": "maxReceiveCount · delivery-limit\nor the client retry budget",
    "n3": "DLQ",
    "n3s": "payload + metadata de muerte",
    "n4": "Triage",
    "n4s": "lee x-death, error.type, delivery count",
    "n5": "Decisión",
    "n5s": "tres salidas, una es segura",
    "loop": "reencolado sin arreglo: muere otra vez",
    "exit_a": "Salida 1 · Arregla y replaya",
    "exit_a1": "repara el payload o el consumidor",
    "exit_a2": "valida contra el schema actual",
    "exit_a3": "republicación controlada a baja tasa",
    "exit_b": "Salida 2 · Descartar",
    "exit_b1": "tóxico sin arreglo u obsoleto",
    "exit_b2": "guarda la evidencia y cierra el incidente",
    "exit_b3": "nunca lo replayes",
    "exit_c": "Salida 3 · Reencolar sin cambios",
    "exit_c1": "válido solo en fallos transitorios",
    "exit_c2": "con un mensaje tóxico este es el bucle",
    "exit_c3": "de vuelta a la DLQ",
    "w1": "1 · Replay sin corregir la causa",
    "w1s": "mismo fallo, segunda muerte — la DLQ crece y nadie aprendió nada",
    "w2": "2 · Replay masivo sin rate limit",
    "w2s": "el arreglo se convierte en el segundo incidente",
    "w3": "3 · Replay a la cola o topic equivocado",
    "w3s": "duplicados para consumidores o pérdida silenciosa",
    "replay_note": "el replay añade un mensaje nuevo — nunca rebobina la historia",
    "legend": "Fuente: modelo de decisión de replay de la receta dead-letter-queue · verde=salida segura, slate=salida terminal, rojo=riesgo de re-envenenamiento",
}


def wrap(text: str, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def txt(x: int, y: int, fill: str, size: int, content: str, weight: int = 400, anchor: str = "start") -> str:
    return (
        f'<text x="{x}" y="{y}" fill="{fill}" font-family="{FONT}" font-size="{size}"'
        f' font-weight="{weight}" text-anchor="{anchor}">{escape(content)}</text>'
    )


def arrow(x1: int, y1: int, x2: int, y2: int, color: str = MUTED, dashed: bool = False, width: int = 2) -> str:
    dash = ' stroke-dasharray="6 5"' if dashed else ""
    return (
        f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{width}"{dash}'
        f' marker-end="url(#arrowhead)"/>'
    )


def defs() -> str:
    return (
        "<defs>"
        '<marker id="arrowhead" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">'
        f'<path d="M0,0 L8,4 L0,8 z" fill="{MUTED}"/>'
        "</marker>"
        "</defs>"
    )


def node(x: int, y: int, w: int, h: int, title: str, sub: str, border: str = STROKE, sub_wrap: int = 30) -> list[str]:
    parts = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{CARD}" stroke="{border}" stroke-width="1.5"/>']
    parts.append(txt(x + w // 2, y + 28, TEXT, 15, title, 700, "middle"))
    yy = y + 50
    lines = sub.split("\n") if "\n" in sub else wrap(sub, sub_wrap)[:2]
    for line in lines[:2]:
        parts.append(txt(x + w // 2, yy, ACCENT, 11, line, 400, "middle"))
        yy += 15
    return parts


def exit_card(x: int, y: int, w: int, h: int, color: str, title: str, lines: list[str], wrapw: int) -> list[str]:
    parts = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{CARD}" stroke="{color}" stroke-width="1.5"/>']
    parts.append(f'<circle cx="{x + 18}" cy="{y + 24}" r="5" fill="{color}"/>')
    parts.append(txt(x + 32, y + 29, TEXT, 14, title, 700))
    yy = y + 54
    for line in lines:
        for wrapped in wrap(line, wrapw)[:2]:
            parts.append(txt(x + 18, yy, SOFT, 11.5, wrapped))
            yy += 15
    return parts


def warning_chip(x: int, y: int, w: int, h: int, title: str, sub: str, wrapw: int) -> list[str]:
    parts = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{BG}" stroke="{RED}" stroke-width="1.5"/>']
    parts.append(txt(x + 16, y + 26, RED, 13, title, 700))
    yy = y + 47
    for line in wrap(sub, wrapw)[:2]:
        parts.append(txt(x + 16, yy, SOFT, 11.5, line))
        yy += 15
    return parts


def build_desktop(t: dict) -> str:
    width = 1180
    height = 660
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(t["title"])}</title>',
        f'<desc id="desc">{escape(t["subtitle"])}</desc>',
        defs(),
        f'<rect width="100%" height="100%" fill="{BG}"/>',
        txt(20, 34, TEXT, 24, t["title"], 700),
        txt(20, 60, MUTED, 13, t["subtitle"]),
    ]

    flow_y, box_w, box_h, gap = 92, 184, 76, 52
    keys = [("n1", "n1s", STROKE), ("n2", "n2s", STROKE), ("n3", "n3s", RED), ("n4", "n4s", STROKE), ("n5", "n5s", AMBER)]
    x = 22
    centers = []
    for i, (key, subkey, border) in enumerate(keys):
        parts.extend(node(x, flow_y, box_w, box_h, t[key], t[subkey], border, 26))
        centers.append((x, x + box_w))
        if i < 4:
            parts.append(arrow(x + box_w + 6, flow_y + box_h // 2, x + box_w + gap - 8, flow_y + box_h // 2))
        x += box_w + gap

    dlq_cx = centers[2][0] + box_w // 2
    dec_cx = centers[4][0] + box_w // 2
    loop_y = flow_y + box_h + 34
    parts.append(
        f'<path d="M {dec_cx} {flow_y + box_h + 4} C {dec_cx} {loop_y + 26}, {dlq_cx} {loop_y + 26}, {dlq_cx} {flow_y + box_h + 6}"'
        f' fill="none" stroke="{RED}" stroke-width="2" stroke-dasharray="6 5" marker-end="url(#arrowhead)"/>'
    )
    label_x = (dlq_cx + dec_cx) // 2
    parts.append(f'<rect x="{label_x - 170}" y="{loop_y + 8}" width="340" height="20" rx="6" fill="{BG}"/>')
    parts.append(txt(label_x, loop_y + 22, RED, 12, t["loop"], 700, "middle"))

    card_y, card_w, card_h, card_gap = 268, 360, 128, 26
    cards = [
        (GREEN, t["exit_a"], [t["exit_a1"], t["exit_a2"], t["exit_a3"]]),
        (SLATE, t["exit_b"], [t["exit_b1"], t["exit_b2"], t["exit_b3"]]),
        (RED, t["exit_c"], [t["exit_c1"], t["exit_c2"], t["exit_c3"]]),
    ]
    cx = 22
    for color, title, lines in cards:
        parts.extend(exit_card(cx, card_y, card_w, card_h, color, title, lines, 46))
        cx += card_w + card_gap

    strip_y = card_y + card_h + 24
    parts.append(txt(22, strip_y, MUTED, 12, t["replay_note"], 400))

    warn_y = strip_y + 14
    warn_w, warn_h, warn_gap = 360, 92, 26
    warnings = [(t["w1"], t["w1s"]), (t["w2"], t["w2s"]), (t["w3"], t["w3s"])]
    cx = 22
    for title, sub in warnings:
        parts.extend(warning_chip(cx, warn_y, warn_w, warn_h, title, sub, 46))
        cx += warn_w + warn_gap

    parts.append(txt(20, height - 16, SLATE, 11, t["legend"]))
    parts.append("</svg>")
    return "\n".join(parts)


def build_mobile(t: dict) -> str:
    width = 640
    height = 1280
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(t["title"])}</title>',
        f'<desc id="desc">{escape(t["subtitle"])}</desc>',
        defs(),
        f'<rect width="100%" height="100%" fill="{BG}"/>',
    ]
    yy = 34
    for line in wrap(t["title"], 38):
        parts.append(txt(20, yy, TEXT, 21, line, 700))
        yy += 26
    yy += 2
    for line in wrap(t["subtitle"], 62)[:2]:
        parts.append(txt(20, yy, MUTED, 12, line))
        yy += 16

    flow_x, box_w, box_h, vgap = 120, 380, 62, 26
    keys = [("n1", "n1s", STROKE), ("n2", "n2s", STROKE), ("n3", "n3s", RED), ("n4", "n4s", STROKE), ("n5", "n5s", AMBER)]
    y = yy + 12
    node_ranges = []
    for i, (key, subkey, border) in enumerate(keys):
        parts.extend(node(flow_x, y, box_w, box_h, t[key], t[subkey], border, 46))
        node_ranges.append((y, y + box_h))
        if i < 4:
            parts.append(arrow(flow_x + box_w // 2, y + box_h + 4, flow_x + box_w // 2, y + box_h + vgap - 6))
        y += box_h + vgap

    dlq_bottom = node_ranges[2][1]
    dec_bottom = node_ranges[4][1]
    loop_x = flow_x - 52
    mid_y = (dlq_bottom + dec_bottom) // 2
    parts.append(
        f'<path d="M {flow_x - 4} {dec_bottom - 12} C {loop_x} {dec_bottom - 12}, {loop_x} {dlq_bottom - 31}, {flow_x - 3} {dlq_bottom - 31}"'
        f' fill="none" stroke="{RED}" stroke-width="2" stroke-dasharray="6 5" marker-end="url(#arrowhead)"/>'
    )
    for i, line in enumerate(wrap(t["loop"], 22)[:3]):
        parts.append(txt(16, mid_y - 20 + i * 14, RED, 11, line, 700))

    y = dec_bottom + vgap + 6
    card_h = 106
    cards = [
        (GREEN, t["exit_a"], [t["exit_a1"], t["exit_a2"], t["exit_a3"]]),
        (SLATE, t["exit_b"], [t["exit_b1"], t["exit_b2"], t["exit_b3"]]),
        (RED, t["exit_c"], [t["exit_c1"], t["exit_c2"], t["exit_c3"]]),
    ]
    for color, title, lines in cards:
        parts.extend(exit_card(20, y, width - 40, card_h, color, title, lines, 68))
        y += card_h + 14

    for line in wrap(t["replay_note"], 66)[:2]:
        parts.append(txt(22, y + 4, MUTED, 12, line))
        y += 17
    y += 12

    warnings = [(t["w1"], t["w1s"]), (t["w2"], t["w2s"]), (t["w3"], t["w3s"])]
    for title, sub in warnings:
        parts.extend(warning_chip(20, y, width - 40, 70, title, sub, 66))
        y += 84

    for line in wrap(t["legend"], 78)[:2]:
        parts.append(txt(20, y + 6, SLATE, 10.5, line))
        y += 14
    parts.append("</svg>")
    height = y + 14
    svg = "\n".join(parts)
    return svg.replace('height="1280" viewBox="0 0 640 1280"', f'height="{height}" viewBox="0 0 640 {height}"', 1)


def translate(svg: str) -> str:
    for english, spanish in sorted(((T[k], ES[k]) for k in T), key=lambda item: len(item[0]), reverse=True):
        svg = svg.replace(escape(english), escape(spanish))
    return svg


def main() -> None:
    (RESULTS / "dlq-replay-flow.svg").write_text(build_desktop(T), encoding="utf-8")
    (RESULTS / "dlq-replay-flow-mobile.svg").write_text(build_mobile(T), encoding="utf-8")
    (RESULTS / "dlq-replay-flow.es.svg").write_text(build_desktop(ES), encoding="utf-8")
    (RESULTS / "dlq-replay-flow-mobile.es.svg").write_text(build_mobile(ES), encoding="utf-8")
    print("built dlq-replay-flow SVG variants")


if __name__ == "__main__":
    main()
