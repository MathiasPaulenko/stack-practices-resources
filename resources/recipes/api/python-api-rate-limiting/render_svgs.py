"""Generates the evidence SVGs for the rate limiting recipe from the measured
JSON datasets in evidence/. Run after the harness:

    python render_svgs.py

Outputs (in evidence/):
    refill-countdown.svg / -mobile.svg   — retry-after countdown vs reality
    race-timeline.svg / -mobile.svg      — interleaving: naive vs atomic
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
EVIDENCE = os.path.join(HERE, "evidence")

GREEN = "#16803c"
RED = "#b42318"
ORANGE = "#b54708"
BLUE = "#175cd3"
GRAY = "#667085"
INK = "#101828"
LIGHT = "#d0d5dd"


def load(name):
    with open(os.path.join(EVIDENCE, name), encoding="utf-8") as f:
        return json.load(f)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def write(name, parts):
    with open(os.path.join(EVIDENCE, name), "w", encoding="utf-8") as f:
        f.write("\n".join(parts) + "\n</svg>\n")


def svg_open(width, height):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">'


def render_refill(width, height, mobile):
    data = load("refill-curve.json")
    probes = data["probes"]
    t_max = max(p["t"] for p in probes) + 1
    promise = data["first_retry_after_promise"]
    success = data["first_success_at_s"]

    left = 52 if not mobile else 40
    right = 16 if not mobile else 10
    top = 78 if not mobile else 64
    bottom = 46 if not mobile else 40
    w = width - left - right
    h = height - top - bottom
    y_max = promise + 2

    def X(t):
        return left + w * t / t_max

    def Y(s):
        return top + h - h * s / y_max

    subtitle = (f"one probe per second after draining the bucket - promise {promise}s, first success at {success}s"
                if not mobile else f"probe per second after draining - promise {promise}s, success at {success}s")
    parts = [svg_open(width, height), '<rect width="100%" height="100%" fill="#ffffff"/>']
    big = not mobile
    parts.append(f'<text x="24" y="34" font-family="Arial, sans-serif" font-size="{20 if big else 15}" font-weight="700" fill="{INK}">Retry-After counts down truthfully</text>')
    parts.append(f'<text x="24" y="{56 if big else 50}" font-family="Arial, sans-serif" font-size="{12 if big else 10}" fill="{GRAY}">{esc(subtitle)}</text>')

    # axes
    parts.append(f'<line x1="{left}" y1="{top + h}" x2="{left + w}" y2="{top + h}" stroke="{LIGHT}" stroke-width="1"/>')
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + h}" stroke="{LIGHT}" stroke-width="1"/>')
    step = 5 if not mobile else 10
    for t in range(0, int(t_max) + 1, step):
        parts.append(f'<text x="{X(t):.1f}" y="{top + h + 16}" text-anchor="middle" font-family="Arial" font-size="10" fill="{GRAY}">{t}s</text>')
    for s in range(0, y_max + 1, 4):
        parts.append(f'<text x="{left - 6}" y="{Y(s) + 3:.1f}" text-anchor="end" font-family="Arial" font-size="10" fill="{GRAY}">{s}s</text>')
        parts.append(f'<line x1="{left}" y1="{Y(s):.1f}" x2="{left + w}" y2="{Y(s):.1f}" stroke="#f2f4f7" stroke-width="1"/>')

    # perfect-countdown reference: from (0, promise) to (promise, 0)
    parts.append(f'<line x1="{X(0):.1f}" y1="{Y(promise):.1f}" x2="{X(promise):.1f}" y2="{Y(0):.1f}" stroke="{GRAY}" stroke-width="1.4" stroke-dasharray="5 4"/>')
    if not mobile:
        parts.append(f'<text x="{X(3.8):.1f}" y="{Y(promise - 3.4):.1f}" font-family="Arial" font-size="11" fill="{GRAY}">perfect countdown</text>')

    # staircase of retry-after values for throttled probes
    throttled = [p for p in probes if not p["allowed"]]
    path = []
    for p in throttled:
        x0, x1 = X(p["t"]), X(p["t"] + 1)
        y = Y(p["retry_after"])
        path.append(f"M {x0:.1f} {y:.1f} H {x1:.1f}")
    parts.append(f'<path d="{" ".join(path)}" stroke="{BLUE}" stroke-width="2" fill="none"/>')
    for p in throttled:
        parts.append(f'<circle cx="{X(p["t"]):.1f}" cy="{Y(p["retry_after"]):.1f}" r="2.6" fill="{BLUE}"/>')

    # successful probes on the zero line
    for p in probes:
        if p["allowed"]:
            parts.append(f'<circle cx="{X(p["t"]):.1f}" cy="{Y(0):.1f}" r="4" fill="{GREEN}"/>')

    # annotation for first success
    parts.append(f'<line x1="{X(success):.1f}" y1="{Y(0):.1f}" x2="{X(success):.1f}" y2="{Y(2.2):.1f}" stroke="{GREEN}" stroke-width="1.4"/>')
    label = f"first success at {success}s - exactly what the first 429 promised" if not mobile else f"first success at {success}s, as promised"
    anchor_x = X(success) + 8
    parts.append(f'<text x="{anchor_x:.1f}" y="{Y(1.6):.1f}" font-family="Arial" font-size="{12 if not mobile else 10}" font-weight="700" fill="{GREEN}" stroke="#ffffff" stroke-width="4" paint-order="stroke">{esc(label)}</text>')

    # legend
    if not mobile:
        ly = height - 12
        parts.append(f'<circle cx="{left + 4}" cy="{ly - 4}" r="3" fill="{BLUE}"/>')
        parts.append(f'<text x="{left + 12}" y="{ly}" font-family="Arial" font-size="11" fill="{GRAY}">429 response, Retry-After value</text>')
        parts.append(f'<circle cx="{left + 260}" cy="{ly - 4}" r="4" fill="{GREEN}"/>')
        parts.append(f'<text x="{left + 268}" y="{ly}" font-family="Arial" font-size="11" fill="{GRAY}">200 response (a token was ready)</text>')

    write(f"refill-countdown{'-mobile' if mobile else ''}.svg", parts)


def render_race(width, height, mobile):
    data = load("race-timeline.json")
    naive = data["naive"]
    atomic = data["atomic"]
    naive_end = max((e["write"] or e["read"])[1] for e in naive)
    atomic_end = max(e["op"][1] for e in atomic)
    t_max = naive_end * 1.03

    first_write_commit = min(e["write"][1] for e in naive if e["write"])
    reads_before = sum(1 for e in naive if e["read"][0] < first_write_commit)

    left = 48 if not mobile else 34
    right = 14 if not mobile else 8
    top = 82 if not mobile else 64
    bottom_axis = 34
    gap = 34 if not mobile else 26
    panel_h = (height - top - bottom_axis - gap) / 2
    w = width - left - right

    def X(t):
        return left + w * t / t_max

    big = not mobile
    subtitle = (f"one trial, 200 concurrent requests per panel - naive passed {data['naive_allowed']}, atomic passed {data['atomic_allowed']} (limit 10)"
                if not mobile else f"200 concurrent requests - naive passed {data['naive_allowed']}, atomic {data['atomic_allowed']} (limit 10)")
    parts = [svg_open(width, height), '<rect width="100%" height="100%" fill="#ffffff"/>']
    title = "Why the naive limiter overcommits: reads before writes" if big else "The race: naive reads before writes"
    parts.append(f'<text x="20" y="{34 if big else 26}" font-family="Arial, sans-serif" font-size="{20 if big else 14}" font-weight="700" fill="{INK}">{esc(title)}</text>')
    parts.append(f'<text x="20" y="{56 if big else 44}" font-family="Arial, sans-serif" font-size="{12 if big else 9}" fill="{GRAY}">{esc(subtitle)}</text>')

    def panel(y0, label, note):
        parts.append(f'<text x="{left}" y="{y0 - 8}" font-family="Arial" font-size="{13 if big else 10}" font-weight="700" fill="{INK}">{esc(label)}</text>')
        if big:
            parts.append(f'<text x="{left + w}" y="{y0 - 8}" text-anchor="end" font-family="Arial" font-size="11" fill="{GRAY}">{esc(note)}</text>')
        parts.append(f'<rect x="{left}" y="{y0}" width="{w}" height="{panel_h}" fill="#f9fafb" stroke="{LIGHT}" stroke-width="1"/>')

    # naive panel: blue read span, red write span, one row per request sorted by read start
    py = top
    panel(py, "naive read-modify-write", "blue: read balance / red: write it back" if big else "blue read / red write")
    n = len(naive)
    for row, e in enumerate(naive):
        y = py + 4 + (panel_h - 8) * row / n
        parts.append(f'<line x1="{X(e["read"][0]):.1f}" y1="{y:.1f}" x2="{X(e["read"][1]):.1f}" y2="{y:.1f}" stroke="{BLUE}" stroke-width="1" stroke-opacity="0.55"/>')
        if e["write"]:
            parts.append(f'<line x1="{X(e["write"][0]):.1f}" y1="{y:.1f}" x2="{X(e["write"][1]):.1f}" y2="{y:.1f}" stroke="{RED}" stroke-width="1" stroke-opacity="0.7"/>')
    fx = X(first_write_commit)
    parts.append(f'<line x1="{fx:.1f}" y1="{py}" x2="{fx:.1f}" y2="{py + panel_h}" stroke="{RED}" stroke-width="1.4" stroke-dasharray="4 3"/>')
    note = (f"first write commits at {first_write_commit:.0f} ms - all {reads_before} of 200 reads were already in flight"
            if big else f"first write at {first_write_commit:.0f} ms; all {reads_before}/200 reads already in flight")
    if big:
        if fx + 460 < left + w:
            parts.append(f'<text x="{fx + 6:.1f}" y="{py + 14}" font-family="Arial" font-size="11" font-weight="700" fill="{RED}" stroke="#ffffff" stroke-width="4" paint-order="stroke">{esc(note)}</text>')
        else:
            parts.append(f'<text x="{fx - 6:.1f}" y="{py + 14}" text-anchor="end" font-family="Arial" font-size="11" font-weight="700" fill="{RED}" stroke="#ffffff" stroke-width="4" paint-order="stroke">{esc(note)}</text>')
    else:
        parts.append(f'<text x="{left + 4}" y="{py + 12}" font-family="Arial" font-size="8.5" font-weight="700" fill="{RED}" stroke="#ffffff" stroke-width="3" paint-order="stroke">{esc(note)}</text>')

    # atomic panel: one green segment per request
    py2 = py + panel_h + gap
    panel(py2, "atomic Lua", "one indivisible operation per request" if big else "one op per request")
    n2 = len(atomic)
    for row, e in enumerate(atomic):
        y = py2 + 4 + (panel_h - 8) * row / n2
        parts.append(f'<line x1="{X(e["op"][0]):.1f}" y1="{y:.1f}" x2="{X(e["op"][1]):.1f}" y2="{y:.1f}" stroke="{GREEN}" stroke-width="1" stroke-opacity="0.6"/>')
    end_x = X(atomic_end)
    note2 = (f"all 200 operations complete by {atomic_end:.0f} ms, serialized inside Redis - exactly 10 pass"
             if big else f"done by {atomic_end:.0f} ms, serialized - exactly 10 pass")
    if big:
        if end_x + 380 < left + w:
            parts.append(f'<text x="{end_x + 6:.1f}" y="{py2 + 14}" font-family="Arial" font-size="11" font-weight="700" fill="{GREEN}" stroke="#ffffff" stroke-width="4" paint-order="stroke">{esc(note2)}</text>')
        else:
            parts.append(f'<text x="{end_x - 4:.1f}" y="{py2 + 14}" text-anchor="end" font-family="Arial" font-size="11" font-weight="700" fill="{GREEN}" stroke="#ffffff" stroke-width="4" paint-order="stroke">{esc(note2)}</text>')
    else:
        parts.append(f'<text x="{left + 4}" y="{py2 + 12}" font-family="Arial" font-size="8.5" font-weight="700" fill="{GREEN}" stroke="#ffffff" stroke-width="3" paint-order="stroke">{esc(note2)}</text>')

    # shared time axis
    axis_y = py2 + panel_h + 10
    step = 50 if t_max > 150 else 20
    for t in range(0, int(t_max) + 1, step):
        parts.append(f'<text x="{X(t):.1f}" y="{axis_y + 12}" text-anchor="middle" font-family="Arial" font-size="10" fill="{GRAY}">{t} ms</text>')

    write(f"race-timeline{'-mobile' if mobile else ''}.svg", parts)


def main():
    render_refill(980, 420, mobile=False)
    render_refill(375, 400, mobile=True)
    render_race(980, 480, mobile=False)
    render_race(375, 430, mobile=True)
    print("SVGs written to", EVIDENCE)


if __name__ == "__main__":
    main()
