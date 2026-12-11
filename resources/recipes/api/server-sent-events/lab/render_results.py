#!/usr/bin/env python3
"""Render the SVG evidence charts from the measured JSON files."""

import html
import json
from pathlib import Path

INK = "#101828"
MUTED = "#667085"
GRID = "#d0d5dd"
PASS = "#16803c"
FAIL = "#b42318"
BLUE = "#155eef"
AMBER = "#b54708"

CASES = [
    ("sse_headers", "headers"),
    ("canonical_exact_bytes", "exact bytes"),
    ("canonical_incremental_flush", "incremental"),
    ("edge_exact_bytes", "edge bytes"),
    ("replay_initial_close", "initial close"),
    ("replay_missed_events", "replay"),
]


def esc(value):
    return html.escape(str(value), quote=True)


def write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content + "\n", encoding="utf-8")
    print("wrote", path)


def text(x, y, value, size=12, color=MUTED, weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" font-family="Arial, sans-serif" font-size="{size}" '
        f'font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def render_matrix(data, out_prefix):
    measured = data["measured_on"]
    backends = list(data["backends"].items())
    width, height = 980, 430
    left, top = 170, 105
    cell_w, cell_h = 126, 58
    rows = ['<svg xmlns="http://www.w3.org/2000/svg" width="980" height="430" viewBox="0 0 980 430">', '<rect width="100%" height="100%" fill="#ffffff"/>']
    rows.append(text(24, 34, "One SSE contract, three backends", 22, INK, 700))
    rows.append(text(24, 58, f"Measured {measured} by lab/run_conformance.py against live HTTP endpoints", 12))
    for index, (_, label) in enumerate(CASES):
        x = left + index * cell_w + cell_w / 2
        rows.append(text(x, 88, label, 11, INK, 700, "middle"))
    for row_index, (name, backend) in enumerate(backends):
        y = top + row_index * 82
        runtime = backend.get("runtime", "")
        rows.append(text(24, y + 24, name, 14, INK, 700))
        rows.append(text(24, y + 43, runtime, 11))
        for col_index, (case_key, _) in enumerate(CASES):
            result = backend["cases"][case_key]
            x = left + col_index * cell_w
            color = PASS if result["pass"] else FAIL
            rows.append(f'<rect x="{x}" y="{y}" width="{cell_w - 10}" height="{cell_h}" rx="6" fill="{color}" opacity="0.12"/>')
            rows.append(f'<rect x="{x}" y="{y}" width="{cell_w - 10}" height="{cell_h}" rx="6" fill="none" stroke="{color}" stroke-width="1.5"/>')
            rows.append(text(x + (cell_w - 10) / 2, y + 28, "PASS" if result["pass"] else "FAIL", 12, color, 700, "middle"))
            detail = ""
            if case_key == "canonical_incremental_flush":
                detail = f"first {result.get('first_frame_ms')} ms"
            elif case_key in ("canonical_exact_bytes", "edge_exact_bytes"):
                detail = f"{result.get('observed_bytes')} bytes"
            elif case_key == "replay_missed_events":
                detail = f"first {result.get('first_chunk_ms')} ms"
            if detail:
                rows.append(text(x + (cell_w - 10) / 2, y + 46, detail, 10, MUTED, 400, "middle"))
    rows.append(text(24, 382, "Incremental means the first frame arrived before the delayed final frame; exact bytes compare the complete wire payload, including edge cases.", 12))
    rows.append("</svg>")
    write(Path(out_prefix + ".svg"), "\n".join(rows))

    width, height = 375, 680
    rows = ['<svg xmlns="http://www.w3.org/2000/svg" width="375" height="680" viewBox="0 0 375 680">', '<rect width="100%" height="100%" fill="#ffffff"/>']
    rows.append(text(18, 30, "One SSE contract, three backends", 18, INK, 700))
    rows.append(text(18, 52, f"Measured {measured}", 11))
    y = 76
    for name, backend in backends:
        rows.append(text(18, y, name, 14, INK, 700))
        rows.append(text(18, y + 16, backend.get("runtime", ""), 10))
        y += 34
        for case_key, label in CASES:
            result = backend["cases"][case_key]
            color = PASS if result["pass"] else FAIL
            rows.append(f'<rect x="18" y="{y}" width="24" height="17" rx="4" fill="{color}" opacity="0.16"/>')
            rows.append(f'<circle cx="30" cy="{y + 8.5}" r="4" fill="{color}"/>')
            rows.append(text(52, y + 12, label, 11, INK, 700))
            rows.append(text(330, y + 12, "PASS" if result["pass"] else "FAIL", 10, color, 700, "end"))
            y += 24
        y += 14
    rows.append(text(18, y + 4, "Generated from conformance-matrix.json", 10))
    rows.append("</svg>")
    write(Path(out_prefix + "-mobile.svg"), "\n".join(rows))


def marker(x, y, label, color, above=True):
    ty = y - 18 if above else y + 30
    return [
        f'<line x1="{x}" y1="{y - 9}" x2="{x}" y2="{y + 9}" stroke="{color}" stroke-width="3"/>',
        text(x, ty, label, 11, color, 700, "middle"),
    ]


def render_reconnect(data, out_prefix):
    events = data["reconnect"]["events"]
    errors = data["reconnect"]["errors"]
    if len(events) < 4 or not errors:
        raise ValueError("browser-events.json does not contain a complete reconnect run")
    base = events[0]["atMs"]
    points = {
        "events 1-2": 0,
        "server closes": round(errors[0]["atMs"] - base),
        "events 3-4": round(events[2]["atMs"] - base),
    }
    end = max(points.values()) + 180
    width, height = 980, 360
    left, right, y = 90, 920, 190
    scale = (right - left) / end

    def x_at(ms):
        return left + ms * scale

    rows = ['<svg xmlns="http://www.w3.org/2000/svg" width="980" height="360" viewBox="0 0 980 360">', '<rect width="100%" height="100%" fill="#ffffff"/>']
    rows.append(text(24, 34, "What EventSource does when the stream drops", 22, INK, 700))
    rows.append(text(24, 58, f"Measured {data['measured_on']} in {data['browser']}; server sends retry: 250", 12))
    rows.append(f'<line x1="{left}" y1="{y}" x2="{right}" y2="{y}" stroke="{GRID}" stroke-width="2"/>')
    for ms in range(0, end + 1, 250):
        x = x_at(ms)
        rows.append(f'<line x1="{x}" y1="{y - 5}" x2="{x}" y2="{y + 5}" stroke="{GRID}" stroke-width="1"/>')
        rows.append(text(x, y + 52, f"{ms} ms", 10, MUTED, 400, "middle"))
    rows += marker(x_at(points["events 1-2"]), y, "events 1-2", BLUE, True)
    rows += marker(x_at(points["server closes"]), y, "server closes", AMBER, False)
    rows += marker(x_at(points["events 3-4"]), y, "events 3-4", PASS, True)
    rows.append(text(90, 282, "On the second HTTP request the browser sent Last-Event-ID: 2; the server replayed only events 3-4.", 13, INK, 700))
    rows.append(text(90, 306, f"Observed close-to-replay gap: {data['reconnect']['resume_after_close_ms']} ms. The client did not resubscribe manually.", 12))
    rows.append("</svg>")
    write(Path(out_prefix + ".svg"), "\n".join(rows))

    width, height = 375, 560
    x, top, bottom = 116, 112, 468
    scale = (bottom - top) / end

    def y_at(ms):
        return top + ms * scale

    rows = ['<svg xmlns="http://www.w3.org/2000/svg" width="375" height="560" viewBox="0 0 375 560">', '<rect width="100%" height="100%" fill="#ffffff"/>']
    rows.append(text(18, 30, "EventSource reconnect behavior", 18, INK, 700))
    rows.append(text(18, 52, f"Measured {data['measured_on']}", 11))
    rows.append(f'<line x1="{x}" y1="{top}" x2="{x}" y2="{bottom}" stroke="{GRID}" stroke-width="2"/>')
    label_offsets = {"events 1-2": -18, "server closes": 22, "events 3-4": 4}
    for label, ms in points.items():
        yy = y_at(ms)
        color = BLUE if label == "events 1-2" else AMBER if label == "server closes" else PASS
        if label == "server closes":
            rows.append(f'<circle cx="{x}" cy="{yy}" r="9" fill="none" stroke="{color}" stroke-width="3"/>')
        else:
            rows.append(f'<circle cx="{x}" cy="{yy}" r="6" fill="{color}"/>')
        label_y = yy + label_offsets[label]
        rows.append(text(x + 18, label_y, label, 12, color, 700))
        rows.append(text(x + 18, label_y + 16, f"+{ms} ms", 10))
    rows.append(text(18, 510, "Second request carried Last-Event-ID: 2.", 12, INK, 700))
    rows.append(text(18, 530, f"Close-to-replay gap: {data['reconnect']['resume_after_close_ms']} ms.", 11))
    rows.append("</svg>")
    write(Path(out_prefix + "-mobile.svg"), "\n".join(rows))


def main():
    root = Path(__file__).resolve().parent.parent
    results = root / "results"
    conformance = json.loads((results / "conformance-matrix.json").read_text(encoding="utf-8"))
    browser = json.loads((results / "browser-events.json").read_text(encoding="utf-8"))
    render_matrix(conformance, str(results / "sse-conformance-matrix"))
    render_reconnect(browser, str(results / "sse-reconnect-timeline"))


if __name__ == "__main__":
    main()
