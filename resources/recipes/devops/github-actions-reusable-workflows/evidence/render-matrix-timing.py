"""Render matrix output timing evidence as SVG charts."""

import json
import textwrap
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "matrix-timing.json"

LANE_COLORS = {
    "fast": "#188038",
    "slow": "#b06000",
    "empty": "#5c667a",
}

LABELS = {
    "en": {
        "title": "Matrix output winner follows timing",
        "short_title": "Matrix output winner follows timing",
        "subtitle": "Same caller matrix, two public runs · seconds from first fanout start",
        "mobile_subtitle": "Two public runs · seconds from first fanout start",
        "run": "run",
        "output": "output",
        "empty": "empty cell",
        "last_non_empty": "last non-empty",
        "note": "The empty cell finishes last in both runs; it does not erase the previous aggregate output.",
        "source": "Source: GitHub Actions jobs API extraction in matrix-timing.json",
    },
    "es": {
        "title": "El ganador del output matrix depende del timing",
        "short_title": "El output matrix depende del timing",
        "subtitle": "La misma matrix del caller, dos runs públicos · segundos desde el primer fanout",
        "mobile_subtitle": "Dos runs públicos · segundos desde el primer fanout",
        "run": "run",
        "output": "output",
        "empty": "celda vacía",
        "last_non_empty": "último no vacío",
        "note": "La celda vacía termina última en ambos runs; no borra el output agregado anterior.",
        "source": "Fuente: extracción de la API de jobs de GitHub Actions en matrix-timing.json",
    },
}


def load() -> dict:
    return json.loads(SOURCE.read_text(encoding="utf-8"))


def lane_label(lang: str, lane: str) -> str:
    if lane == "empty":
        return LABELS[lang]["empty"]
    return lane


def svg_text(x: float, y: float, size: int, text: str, color: str = "#172033", weight: int = 400, family: str = "Arial, sans-serif", anchor: str = "start") -> str:
    return f'<text x="{x:.1f}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{escape(text)}</text>'


def render_panel(run: dict, lang: str, top: int, width: int, mobile: bool) -> tuple[list[str], int]:
    labels = LABELS[lang]
    scale = 26
    if mobile:
        panel_x = 20
        panel_width = width - 40
        label_x = 34
        timeline_x = 116
        timeline_width = width - timeline_x - 32
        header_size = 14
        lane_size = 13
        bar_text_size = 11
        lane_gap = 36
        first_lane_y = top + 76
        panel_height = 204
    else:
        panel_x = 32
        panel_width = width - 64
        label_x = 52
        timeline_x = 230
        timeline_width = width - timeline_x - 60
        header_size = 16
        lane_size = 14
        bar_text_size = 12
        lane_gap = 36
        first_lane_y = top + 78
        panel_height = 178
    right = panel_x + panel_width
    parts = [
        f'<rect x="{panel_x}" y="{top}" width="{panel_width}" height="{panel_height}" rx="10" fill="#f8fafc"/>',
        svg_text(panel_x + 20, top + 28, header_size, f'{labels["run"]} {run["runId"]} → {labels["output"]}={run["observedOutput"]}', weight=700),
        svg_text(panel_x + 20, top + 49, 11 if mobile else 13, f'{run["jobs"][0]["startedAt"].replace("T", " ").removesuffix("Z")} UTC · {labels["last_non_empty"]}: {run["observedOutput"]}', color="#5c667a", family="Consolas, monospace"),
    ]
    axis_y = top + (65 if mobile else 67)
    for tick in range(0, scale + 1, 5):
        x = timeline_x + (tick / scale) * timeline_width
        parts.extend([
            f'<line x1="{x:.1f}" y1="{axis_y}" x2="{x:.1f}" y2="{first_lane_y + lane_gap * 2 + 17}" stroke="#d9e0ea" stroke-width="1"/>',
            svg_text(x, axis_y - 4, 10, f'{tick}s', color="#5c667a", anchor="middle"),
        ])
    winner = next(job for job in run["jobs"] if job["lane"] == run["observedOutput"])
    empty = next(job for job in run["jobs"] if job["lane"] == "empty")
    for index, job in enumerate(run["jobs"]):
        lane_y = first_lane_y + index * lane_gap
        start_x = timeline_x + (job["startOffsetSeconds"] / scale) * timeline_width
        end_x = timeline_x + (job["endOffsetSeconds"] / scale) * timeline_width
        bar_width = end_x - start_x
        color = LANE_COLORS[job["lane"]]
        range_text = f'{job["startOffsetSeconds"]}→{job["endOffsetSeconds"]}s'
        parts.extend([
            svg_text(label_x, lane_y + 14, lane_size, lane_label(lang, job["lane"]), color="#172033", weight=700, family="Consolas, monospace"),
            f'<rect x="{start_x:.1f}" y="{lane_y}" width="{bar_width:.1f}" height="20" rx="6" fill="{color}"/>',
            svg_text(start_x + 7, lane_y + 14, bar_text_size, range_text, color="#ffffff", weight=700),
        ])
        if job["lane"] == run["observedOutput"]:
            parts.extend([
                f'<circle cx="{end_x:.1f}" cy="{lane_y + 10}" r="5" fill="#ffffff" stroke="{color}" stroke-width="3"/>',
            ])
    return parts, panel_height


def render(lang: str, mobile: bool = False) -> str:
    data = load()
    labels = LABELS[lang]
    width = 420 if mobile else 980
    title = labels["short_title"] if mobile else labels["title"]
    if mobile:
        title_size = 17
        subtitle_size = 12
        first_top = 88
        gap = 14
    else:
        title_size = 24
        subtitle_size = 14
        first_top = 96
        gap = 18
    panels = []
    top = first_top
    panel_height = 0
    for run in data["runs"]:
        rendered, panel_height = render_panel(run, lang, top, width, mobile)
        panels.extend(rendered)
        top += panel_height + gap
    note_y = top + 4
    note_lines = textwrap.wrap(labels["note"], width=44 if mobile else 116)
    notes = []
    for line in note_lines:
        notes.append(svg_text(20 if mobile else 32, note_y, 12 if mobile else 13, line, color="#42506a"))
        note_y += 17 if mobile else 18
    height = note_y + 18
    title_lines = textwrap.wrap(title, width=43) if mobile else [title]
    title_parts = []
    title_y = 30 if mobile else 38
    for line in title_lines:
        title_parts.append(svg_text(20 if mobile else 32, title_y, title_size, line, weight=700))
        title_y += 22 if mobile else 0
    subtitle_y = (54 if len(title_lines) == 1 else 74) if mobile else 64
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{escape(labels["title"])}</title>',
        f'<desc id="desc">{escape(labels["note"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        *title_parts,
        svg_text(20 if mobile else 32, subtitle_y, subtitle_size, labels["mobile_subtitle"] if mobile else labels["subtitle"], color="#5c667a"),
        *panels,
        *notes,
        svg_text(20 if mobile else 32, height - 10, 11 if mobile else 12, labels["source"], color="#5c667a"),
        '</svg>',
    ]
    return "\n".join(parts) + "\n"


def main() -> None:
    for lang, suffix in [("en", ""), ("es", ".es")]:
        (HERE / f"workflow-call-matrix-timing{suffix}.svg").write_text(render(lang), encoding="utf-8", newline="\n")
        (HERE / f"workflow-call-matrix-timing-mobile{suffix}.svg").write_text(render(lang, mobile=True), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
