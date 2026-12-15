"""Render the rate-limit window evidence SVG from the verified wire transcript."""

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
GREEN = "#0e7a4f"
RED = "#c43d3d"
PALE_BLUE = "#eef5fc"
PALE_GREEN = "#eef8f2"
PALE_RED = "#fdf1f0"
WHITE = "#ffffff"

T = {
    "en": {
        "title": "The 429 response tells the client when the window opens again",
        "subtitle": "The deterministic clock advances between requests. Two requests are allowed in each 60-second demo window.",
        "window_one": "window 1 · 0–60 s",
        "window_two": "window 2 starts",
        "accepted": "accepted",
        "rejected": "rejected",
        "remaining": "remaining {count}",
        "retry_after": "Retry-After: {seconds} s",
        "after_reset": "remaining {count} after reset",
        "source": "Source: results/wire-contract.json · rate_limit_first through rate_limit_after_reset",
        "seconds": "seconds",
    },
    "es": {
        "title": "La respuesta 429 le dice al cliente cuándo se abre otra vez la ventana",
        "subtitle": "El reloj determinista avanza entre peticiones. La ventana demo admite dos requests cada 60 segundos.",
        "window_one": "ventana 1 · 0–60 s",
        "window_two": "empieza la ventana 2",
        "accepted": "aceptada",
        "rejected": "rechazada",
        "remaining": "remaining {count}",
        "retry_after": "Retry-After: {seconds} s",
        "after_reset": "remaining {count} tras el reset",
        "source": "Fuente: results/wire-contract.json · rate_limit_first a rate_limit_after_reset",
        "seconds": "segundos",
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


def wrapped(parts, x, y, content, width, size=11, fill=INK, line_height=14):
    lines = textwrap.wrap(content, width=width, break_long_words=False)
    for index, line in enumerate(lines):
        text(parts, x, y + index * line_height, line, size=size, fill=fill)
    return y + len(lines) * line_height


def svg_open(width: int, height: int) -> list[str]:
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" font-family="{FONT}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]


def rect(parts, x, y, width, height, fill=WHITE, stroke=GRID, radius=8):
    parts.append(
        f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius}" fill="{fill}" stroke="{stroke}"/>'
    )


def load_points(path: Path, lang: str) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    scenarios = {item["name"]: item for item in data["scenarios"]}
    labels = T[lang]
    names = ["rate_limit_first", "rate_limit_second", "rate_limit_rejected", "rate_limit_after_reset"]
    points = []
    for name in names:
        item = scenarios[name]
        headers = item["response"]["headers"]
        status = item["response"]["status"]
        if status == 429:
            detail = labels["retry_after"].format(seconds=headers["retry-after"])
        elif name == "rate_limit_after_reset":
            detail = labels["after_reset"].format(count=headers["x-ratelimit-remaining"])
        else:
            detail = labels["remaining"].format(count=headers["x-ratelimit-remaining"])
        points.append(
            {
                "seconds": item["at_seconds"],
                "status": status,
                "detail": detail,
                "request_id": headers["x-request-id"],
                "label": labels["accepted"] if status == 200 else labels["rejected"],
            }
        )
    return points


def draw_desktop(points: list[dict], lang: str) -> str:
    labels = T[lang]
    width, height = 920, 400
    parts = svg_open(width, height)
    text(parts, 28, 38, labels["title"], size=20, weight="600")
    wrapped(parts, 28, 60, labels["subtitle"], width=128, size=12, fill=MUTED, line_height=15)

    plot_x, plot_w = 70, 790
    axis_y = 185
    x_max = 70

    def xmap(seconds):
        return plot_x + (seconds / x_max) * plot_w

    parts.append(f'<rect x="{xmap(0)}" y="102" width="{xmap(60) - xmap(0)}" height="166" fill="{PALE_BLUE}"/>')
    parts.append(f'<rect x="{xmap(60)}" y="102" width="{plot_x + plot_w - xmap(60)}" height="166" fill="{PALE_GREEN}"/>')
    text(parts, xmap(30), 121, labels["window_one"], size=11.5, fill=MUTED, anchor="middle", weight="600")
    text(parts, xmap(60) + 10, 121, labels["window_two"], size=11.5, fill=MUTED, weight="600")
    parts.append(f'<line x1="{xmap(60)}" y1="102" x2="{xmap(60)}" y2="268" stroke="{GREEN}" stroke-width="1.5" stroke-dasharray="5 4"/>')

    for seconds in range(0, 61, 10):
        x = xmap(seconds)
        parts.append(f'<line x1="{x}" y1="{axis_y}" x2="{x}" y2="{axis_y + 8}" stroke="{MUTED}"/>')
        text(parts, x, axis_y + 25, str(seconds), size=10.5, fill=MUTED, anchor="middle")
    parts.append(f'<line x1="{plot_x}" y1="{axis_y}" x2="{plot_x + plot_w}" y2="{axis_y}" stroke="{MUTED}" stroke-width="1.8"/>')
    text(parts, plot_x + plot_w, axis_y + 43, labels["seconds"], size=10.5, fill=MUTED, anchor="end")

    for index, point in enumerate(points):
        x = xmap(point["seconds"])
        above = index in (0, 2)
        card_y = 132 if above else 220
        color = RED if point["status"] == 429 else GREEN
        connector_end = axis_y - 8 if above else axis_y + 8
        connector_start = card_y + 48 if above else card_y
        parts.append(f'<line x1="{x}" y1="{connector_start}" x2="{x}" y2="{connector_end}" stroke="{GRID}" stroke-width="1.2"/>')
        parts.append(f'<circle cx="{x}" cy="{axis_y}" r="6" fill="{color}" stroke="#ffffff" stroke-width="2"/>')
        card_x = min(max(x - 72, 22), width - 190)
        rect(parts, card_x, card_y, 168, 48, fill=PALE_RED if point["status"] == 429 else WHITE)
        text(parts, card_x + 10, card_y + 18, f"{point['seconds']} s · {point['status']} {point['label']}", size=10.6, fill=color, weight="600")
        text(parts, card_x + 10, card_y + 35, point["detail"], size=10.2, fill=MUTED)

    wait_x1 = xmap(20)
    wait_x2 = xmap(60)
    parts.append(f'<line x1="{wait_x1}" y1="292" x2="{wait_x2}" y2="292" stroke="{RED}" stroke-width="1.5"/>')
    parts.append(f'<line x1="{wait_x1}" y1="287" x2="{wait_x1}" y2="297" stroke="{RED}" stroke-width="1.5"/>')
    parts.append(f'<line x1="{wait_x2}" y1="287" x2="{wait_x2}" y2="297" stroke="{RED}" stroke-width="1.5"/>')
    text(parts, (wait_x1 + wait_x2) / 2, 315, labels["retry_after"].format(seconds=40), size=11, fill=RED, anchor="middle", weight="600")
    wrapped(parts, 28, 374, labels["source"], width=132, size=10.5, fill=MUTED, line_height=12)
    parts.append("</svg>")
    return "\n".join(parts)


def draw_mobile(points: list[dict], lang: str) -> str:
    labels = T[lang]
    width, height = 360, 570
    parts = svg_open(width, height)
    title_lines = textwrap.wrap(labels["title"], width=43, break_long_words=False)
    for index, line in enumerate(title_lines):
        text(parts, 20, 28 + index * 18, line, size=15, weight="600")
    subtitle_y = 28 + len(title_lines) * 18 + 8
    subtitle_end = wrapped(parts, 20, subtitle_y, labels["subtitle"], width=61, size=10.5, fill=MUTED, line_height=13)

    rail_x = 54
    rail_top = subtitle_end + 18
    rail_h = 350
    x_max = 70

    def ymap(seconds):
        return rail_top + (seconds / x_max) * rail_h

    boundary_y = ymap(60)
    parts.append(f'<rect x="{rail_x - 11}" y="{rail_top}" width="22" height="{boundary_y - rail_top}" fill="{PALE_BLUE}"/>')
    parts.append(f'<rect x="{rail_x - 11}" y="{boundary_y}" width="22" height="{rail_top + rail_h - boundary_y}" fill="{PALE_GREEN}"/>')
    parts.append(f'<line x1="{rail_x}" y1="{rail_top}" x2="{rail_x}" y2="{rail_top + rail_h}" stroke="{MUTED}" stroke-width="1.8"/>')
    parts.append(f'<line x1="{rail_x - 14}" y1="{boundary_y}" x2="{rail_x + 14}" y2="{boundary_y}" stroke="{GREEN}" stroke-width="1.5" stroke-dasharray="4 3"/>')
    text(parts, 20, rail_top - 7, labels["window_one"], size=9.5, fill=MUTED)
    text(parts, 20, boundary_y + 15, "60 s", size=9.5, fill=GREEN, weight="600")

    card_positions = [rail_top + 4, rail_top + 92, rail_top + 180, rail_top + 282]
    for point, card_y in zip(points, card_positions):
        marker_y = ymap(point["seconds"])
        color = RED if point["status"] == 429 else GREEN
        parts.append(f'<circle cx="{rail_x}" cy="{marker_y}" r="6" fill="{color}" stroke="#ffffff" stroke-width="2"/>')
        parts.append(f'<line x1="{rail_x + 6}" y1="{marker_y}" x2="86" y2="{card_y + 25}" stroke="{GRID}" stroke-width="1.2"/>')
        rect(parts, 88, card_y, 250, 64, fill=PALE_RED if point["status"] == 429 else WHITE)
        text(parts, 100, card_y + 19, f"{point['seconds']} s · {point['status']} {point['label']}", size=10.7, fill=color, weight="600")
        text(parts, 100, card_y + 38, point["detail"], size=10.1, fill=MUTED)
        text(parts, 100, card_y + 55, point["request_id"], size=8.8, fill=MUTED)

    wrapped(parts, 20, height - 14, labels["source"], width=65, size=9, fill=MUTED, line_height=10)
    parts.append("</svg>")
    return "\n".join(parts)


def render_all(input_path: Path, output_dir: Path) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for lang in ("en", "es"):
        points = load_points(input_path, lang)
        suffix = "" if lang == "en" else ".es"
        variants = {
            f"rest-api-rate-limit-window{suffix}.svg": draw_desktop(points, lang),
            f"rest-api-rate-limit-window-mobile{suffix}.svg": draw_mobile(points, lang),
        }
        for filename, svg in variants.items():
            path = output_dir / filename
            path.write_text(svg, encoding="utf-8")
            written.append(path)
    return written


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", default=str(TRANSCRIPT))
    parser.add_argument("--output-dir", default=str(ROOT / "results" / "assets"))
    args = parser.parse_args()
    for path in render_all(Path(args.input), Path(args.output_dir)):
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
