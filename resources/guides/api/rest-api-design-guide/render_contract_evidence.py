"""Render data-backed SVG evidence from the verified wire transcript."""

import argparse
import json
import textwrap
from pathlib import Path

ROOT = Path(__file__).parent
TRANSCRIPT = ROOT / "results" / "wire-contract.json"
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"
INK = "#1c2530"
MUTED = "#5c6b7a"
GRID = "#dbe3ea"
BLUE = "#1e62b3"
GREEN = "#0e7a4f"
RED = "#c43d3d"
AMBER = "#b3451e"
PALE_BLUE = "#eef5fc"
PALE_GREEN = "#eef8f2"
PALE_RED = "#fdf1f0"
WHITE = "#ffffff"

T = {
    "en": {
        "race_title": "A stale write loses the race without overwriting newer state",
        "race_subtitle": "Consecutive calls from the verified harness. Both editors read the same validator; the first valid write rotates it, and the older write is rejected.",
        "step": "Step {number}",
        "editor_a_reads": "Editor A reads",
        "editor_b_reads": "Editor B reads",
        "editor_b_writes": "Editor B writes first",
        "editor_a_retries": "Editor A retries old state",
        "stored_state": "stored state after the step",
        "unchanged": "unchanged",
        "rejected": "rejected write",
        "race_source": "Source: results/wire-contract.json · scenarios read_order_with_etag through read_order_after_stale_write",
        "rate_title": "The 429 response tells the client when the window opens again",
        "rate_subtitle": "The deterministic clock advances between requests. Two requests are allowed in each 60-second demo window.",
        "window_one": "window 1 · 0–60 s",
        "window_two": "window 2 starts",
        "accepted": "accepted",
        "rejected_status": "rejected",
        "remaining": "remaining {count}",
        "retry_after": "Retry-After: {seconds} s",
        "after_reset": "remaining {count} after reset",
        "rate_source": "Source: results/wire-contract.json · rate_limit_first through rate_limit_after_reset",
        "seconds": "{seconds} s",
    },
    "es": {
        "race_title": "Una escritura vieja pierde la carrera sin pisar el estado nuevo",
        "race_subtitle": "Llamadas consecutivas del harness verificado. Los dos editores leen el mismo validador; la primera escritura válida lo rota y la escritura vieja es rechazada.",
        "step": "Paso {number}",
        "editor_a_reads": "El editor A lee",
        "editor_b_reads": "El editor B lee",
        "editor_b_writes": "El editor B escribe primero",
        "editor_a_retries": "El editor A reintenta viejo",
        "stored_state": "estado guardado después del paso",
        "unchanged": "sin cambios",
        "rejected": "escritura rechazada",
        "race_source": "Fuente: results/wire-contract.json · escenarios read_order_with_etag a read_order_after_stale_write",
        "rate_title": "La respuesta 429 le dice al cliente cuándo se abre otra vez la ventana",
        "rate_subtitle": "El reloj determinista avanza entre peticiones. La ventana demo admite dos requests cada 60 segundos.",
        "window_one": "ventana 1 · 0–60 s",
        "window_two": "empieza la ventana 2",
        "accepted": "aceptada",
        "rejected_status": "rechazada",
        "remaining": "remaining {count}",
        "retry_after": "Retry-After: {seconds} s",
        "after_reset": "remaining {count} tras el reset",
        "rate_source": "Fuente: results/wire-contract.json · rate_limit_first a rate_limit_after_reset",
        "seconds": "{seconds} s",
    },
}


def esc(value) -> str:
    return str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def text(parts, x, y, content, size=12, fill=INK, anchor="start", weight=None):
    weight_attr = f' font-weight="{weight}"' if weight else ""
    parts.append(
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
        f'font-family="{FONT}"{weight_attr}>{esc(content)}</text>'
    )


def multiline(parts, x, y, content, width, size=11, fill=INK, line_height=14, weight=None):
    for index, line in enumerate(textwrap.wrap(content, width=width, break_long_words=False)):
        text(parts, x, y + index * line_height, line, size=size, fill=fill, weight=weight)
    return y + len(textwrap.wrap(content, width=width, break_long_words=False)) * line_height


def svg_open(width: int, height: int) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-family="{FONT}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        '<defs><marker id="arrow" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">'
        '<path d="M 0 0 L 10 5 L 0 10 z" fill="#5c6b7a"/></marker></defs>',
    ]


def rounded_rect(parts, x, y, width, height, fill=WHITE, stroke=GRID, radius=10, stroke_width=1):
    parts.append(
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="{stroke_width}"/>'
    )


def scenario_map(data):
    return {item["name"]: item for item in data["scenarios"]}


def status_fill(status: int) -> str:
    if status == 429 or status == 412:
        return RED
    if status >= 400:
        return AMBER
    return GREEN


def load_data(path: Path):
    return scenario_map(json.loads(path.read_text(encoding="utf-8")))


def race_steps(scenarios, lang):
    labels = T[lang]
    read_a = scenarios["read_order_with_etag"]
    read_b = scenarios["read_order_with_etag_second_editor"]
    success = scenarios["conditional_write_success"]
    stale = scenarios["conditional_write_412"]
    after = scenarios["read_order_after_stale_write"]

    def status_line(item):
        status = item["response"]["status"]
        etag = item["response"]["headers"].get("etag")
        return f"{status} · ETag {etag}" if etag else f"{status} · {item['response']['body']['error']['code']}"

    return [
        {
            "label": labels["editor_a_reads"],
            "request": "GET /v1/orders/ord_789",
            "status": status_line(read_a),
            "detail": read_a["response"]["headers"]["x-request-id"],
            "state": f"ETag {read_a['response']['headers']['etag']} · status {read_a['response']['body']['status']}",
            "item": read_a,
        },
        {
            "label": labels["editor_b_reads"],
            "request": "GET /v1/orders/ord_789",
            "status": status_line(read_b),
            "detail": read_b["response"]["headers"]["x-request-id"],
            "state": labels["unchanged"],
            "item": read_b,
        },
        {
            "label": labels["editor_b_writes"],
            "request": 'PATCH · If-Match "ord789-v1"',
            "status": status_line(success),
            "detail": f"status {success['response']['body']['status']}",
            "state": f"ETag {success['response']['headers']['etag']} · status {success['response']['body']['status']}",
            "item": success,
        },
        {
            "label": labels["editor_a_retries"],
            "request": 'PATCH · If-Match "ord789-v1"',
            "status": status_line(stale),
            "detail": f"after: ETag {after['response']['headers']['etag']} · status {after['response']['body']['status']}",
            "state": labels["rejected"],
            "item": stale,
        },
    ]


def draw_race_desktop(scenarios, lang):
    labels = T[lang]
    width, height = 920, 420
    parts = svg_open(width, height)
    text(parts, 28, 38, labels["race_title"], size=20, weight="600")
    multiline(parts, 28, 60, labels["race_subtitle"], width=126, size=12, fill=MUTED, line_height=15)

    steps = race_steps(scenarios, lang)
    card_w, card_h, gap = 200, 170, 20
    y = 102
    for index, step in enumerate(steps):
        x = 20 + index * (card_w + gap)
        rounded_rect(parts, x, y, card_w, card_h, fill=WHITE, stroke=GRID)
        color = status_fill(step["item"]["response"]["status"])
        parts.append(f'<circle cx="{x + 19}" cy="{y + 22}" r="12" fill="{color}"/>')
        text(parts, x + 19, y + 26, str(index + 1), size=11, fill=WHITE, anchor="middle", weight="600")
        text(parts, 
