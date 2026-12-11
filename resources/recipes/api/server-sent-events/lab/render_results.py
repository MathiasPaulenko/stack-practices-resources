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


def stats(values):
    ordered = sorted(values)
    mid = len(ordered) // 2
    median = ordered[mid] if len(ordered) % 2 else (ordered[mid - 1] + ordered[mid]) / 2
    return min(ordered), median, max(ordered)


def render_flush_distribution(data, out_prefix):
    backends = list(data["backends"].items())
    repeats = data["repeats_per_backend"]
    max_ms = 550
    colors = [BLUE, AMBER, PASS]

    def x_at(ms, left, right):
        return left + (ms / max_ms) * (right - left)

    width, height = 980, 440
    left, right = 150, 830
    top, row_h, group_gap = 102, 28, 20
    rows = ['<svg xmlns="http://www.w3.org/2000/svg" width="980" height="440" viewBox="0 0 980 440">', '<rect width="100%" height="100%" fill="#ffffff"/>']
    rows.append(text(24, 34, "Flush timing repeated, not a single lucky run", 22, INK, 700))
    rows.append(text(24, 58, f"Measured {data['measured_on']} · {repeats} canonical requests per backend · dots are individual runs", 12))
    legend_x = 620
    for frame_index, label in enumerate(["frame 1", "frame 2", "frame 3"]):
        x = legend_x + frame_index * 82
        rows.append(f'<circle cx="{x}" cy="72" r="4" fill="{colors[frame_index]}"/>')
        rows.append(text(x + 9, 76, label, 10, MUTED))
    for ms in [0, 250, 500]:
        x = x_at(ms, left, right)
        rows.append(f'<line x1="{x}" y1="82" x2="{x}" y2="388" stroke="{GRID}" stroke-width="1"/>')
        rows.append(text(x, 398, f"{ms} ms", 10, MUTED, 400, "middle"))
    y = top
    for name, backend in backends:
        rows.append(text(24, y + 40, name, 14, INK, 700))
        rows.append(text(24, y + 58, backend.get("runtime", ""), 10))
        for frame_index in range(3):
            values = [run["frame_times_ms"][frame_index] for run in backend["runs"]]
            low, median, high = stats(values)
            cy = y + frame_index * row_h
            for run_index, value in enumerate(values):
                jitter = ((run_index % 5) - 2) * 2
                rows.append(f'<circle cx="{x_at(value, left, right)}" cy="{cy + jitter}" r="4" fill="{colors[frame_index]}" opacity="0.55"/>')
            rows.append(f'<line x1="{x_at(median, left, right)}" y1="{cy - 10}" x2="{x_at(median, left, right)}" y2="{cy + 10}" stroke="{colors[frame_index]}" stroke-width="2"/>')
            rows.append(text(right + 8, cy + 4, f"median {median:.2f} ms", 10, colors[frame_index], 700))
        y += 3 * row_h + group_gap
    rows.append(text(24, 424, "Every repeated request produced exactly three flushed chunks; the delayed third frame stayed near 500 ms in all backends.", 12))
    rows.append("</svg>")
    write(Path(out_prefix + ".svg"), "\n".join(rows))

    width, height = 375, 650
    left, right = 76, 330
    top, row_h, group_gap = 96, 36, 18
    rows = ['<svg xmlns="http://www.w3.org/2000/svg" width="375" height="650" viewBox="0 0 375 650">', '<rect width="100%" height="100%" fill="#ffffff"/>']
    rows.append(text(18, 30, "Repeated flush timing", 18, INK, 700))
    rows.append(text(18, 52, f"{repeats} requests per backend · {data['measured_on']}", 10))
    for ms in [0, 250, 500]:
        x = x_at(ms, left, right)
        rows.append(f'<line x1="{x}" y1="76" x2="{x}" y2="600" stroke="{GRID}" stroke-width="1"/>')
        rows.append(text(x, 620, f"{ms} ms", 9, MUTED, 400, "middle"))
    y = top
    for name, backend in backends:
        rows.append(text(18, y - 22, name, 13, INK, 700))
        for frame_index in range(3):
            values = [run["frame_times_ms"][frame_index] for run in backend["runs"]]
            low, median, high = stats(values)
            cy = y + frame_index * row_h
            rows.append(text(18, cy + 4, f"f{frame_index + 1}", 9, MUTED))
            for run_index, value in enumerate(values):
                jitter = ((run_index % 5) - 2) * 2
                rows.append(f'<circle cx="{x_at(value, left, right)}" cy="{cy + jitter}" r="3" fill="{colors[frame_index]}" opacity="0.55"/>')
            rows.append(f'<line x1="{x_at(median, left, right)}" y1="{cy - 9}" x2="{x_at(median, left, right)}" y2="{cy + 9}" stroke="{colors[frame_index]}" stroke-width="2"/>')
            rows.append(text(right + 4, cy + 4, f"{median:.1f}", 9, colors[frame_index], 700))
        y += 3 * row_h + group_gap
    rows.append(text(18, 638, "Generated from flush-distribution.json", 10))
    rows.append("</svg>")
    write(Path(out_prefix + "-mobile.svg"), "\n".join(rows))


def render_edge_cases(data, out_prefix):
    measured = data["measured_on"]
    events = data["edge"]["events"]
    checks = data["edge"]["checks"]
    if len(events) != 3 or not all(checks.values()):
        raise ValueError("browser-events.json does not contain the expected edge-case run")
    cases = [
        ("foo: ignored", "unknown field", "event dispatched", f'data="{events[0]["data"]}", lastEventId="{events[0]["lastEventId"]}"'),
        ("retry: nope", "invalid control field", "field ignored", f'next event "{events[1]["data"]}" still dispatched'),
        ("id: bad\\0id", "NUL inside id", "id ignored", f'lastEventId stayed "{events[2]["lastEventId"]}"'),
        ("EOF before blank line", "incomplete final block", "never dispatched", "trailing bytes discarded"),
    ]
    width, height = 980, 430
    rows = ['<svg xmlns="http://www.w3.org/2000/svg" width="980" height="430" viewBox="0 0 980 430">', '<rect width="100%" height="100%" fill="#ffffff"/>']
    rows.append(text(24, 34, "What Chromium did with awkward SSE bytes", 22, INK, 700))
    rows.append(text(24, 58, f"Measured {measured} in {data['browser']} · generated from browser-events.json", 12))
    rows.append(text(34, 92, "wire input", 12, INK, 700))
    rows.append(text(520, 92, "browser result", 12, INK, 700))
    y = 116
    for wire, kind, result, detail in cases:
        rows.append(f'<rect x="24" y="{y - 24}" width="932" height="62" rx="8" fill="#f9fafb" stroke="{GRID}"/>')
        rows.append(text(44, y, wire, 14, INK, 700))
        rows.append(text(44, y + 20, kind, 11))
        rows.append(f'<circle cx="522" cy="{y - 2}" r="7" fill="{PASS}"/>')
        rows.append(text(540, y, result, 13, PASS, 700))
        rows.append(text(540, y + 20, detail, 11))
        y += 72
    rows.append(text(24, 410, "The fourth input has no closing blank line, so the parser never turns those bytes into an event.", 11))
    rows.append("</svg>")
    write(Path(out_prefix + ".svg"), "\n".join(rows))

    width, height = 375, 610
    rows = ['<svg xmlns="http://www.w3.org/2000/svg" width="375" height="610" viewBox="0 0 375 610">', '<rect width="100%" height="100%" fill="#ffffff"/>']
    rows.append(text(18, 30, "Chromium edge-case results", 18, INK, 700))
    rows.append(text(18, 52, f"Measured {measured}", 10))
    y = 82
    for wire, kind, result, detail in cases:
        rows.append(f'<rect x="16" y="{y}" width="343" height="112" rx="8" fill="#f9fafb" stroke="{GRID}"/>')
        rows.append(text(30, y + 26, wire, 13, INK, 700))
        rows.append(text(30, y + 45, kind, 10))
        rows.append(f'<circle cx="38" cy="{y + 72}" r="6" fill="{PASS}"/>')
        rows.append(text(52, y + 76, result, 11, PASS, 700))
        rows.append(text(52, y + 96, detail, 10))
        y += 124
    rows.append(text(18, 594, "Generated from browser-events.json", 10))
    rows.append("</svg>")
    write(Path(out_prefix + "-mobile.svg"), "\n".join(rows))


def main():
    root = Path(__file__).resolve().parent.parent
    results = root / "results"
    conformance = json.loads((results / "conformance-matrix.json").read_text(encoding="utf-8"))
    browser = json.loads((results / "browser-events.json").read_text(encoding="utf-8"))
    flush = json.loads((results / "flush-distribution.json").read_text(encoding="utf-8"))
    render_matrix(conformance, str(results / "sse-conformance-matrix"))
    render_reconnect(browser, str(results / "sse-reconnect-timeline"))
    render_flush_distribution(flush, str(results / "sse-flush-runs"))
    render_edge_cases(browser, str(results / "sse-edge-cases"))


if __name__ == "__main__":
    main()
