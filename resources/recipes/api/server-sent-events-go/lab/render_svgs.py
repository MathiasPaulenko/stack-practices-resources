"""Generates the evidence SVGs for the SSE-in-Go recipe from the measured
JSON datasets in results/. Run after the matrix:

    python lab/render_svgs.py

Outputs (in results/):
    sse-delivery-timeline.svg / -mobile.svg   — when bytes arrived per scenario
    sse-churn-goroutines.svg / -mobile.svg    — goroutines before/after churn
    sse-slow-consumer.svg / -mobile.svg       — drops and eviction over time
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
RESULTS = os.path.normpath(os.path.join(HERE, "..", "results"))

GREEN = "#16803c"
RED = "#b42318"
ORANGE = "#b54708"
GRAY = "#667085"
INK = "#101828"


def load(name):
    with open(os.path.join(RESULTS, name), encoding="utf-8") as f:
        return json.load(f)


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def header(width, height, title, subtitle):
    return [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="24" y="34" font-family="Arial, sans-serif" font-size="22" font-weight="700" fill="{INK}">{esc(title)}</text>',
        f'<text x="24" y="58" font-family="Arial, sans-serif" font-size="12" fill="{GRAY}">{esc(subtitle)}</text>',
    ]


def scenario_row(parts, x, y, w, window_ms, reads, end_reason, end_ms):
    """Draw one timeline strip: dots for each chunk arrival over the window."""
    parts.append(f'<line x1="{x}" y1="{y}" x2="{x + w}" y2="{y}" stroke="#d0d5dd" stroke-width="1"/>')
    for sec in range(0, int(window_ms / 1000) + 1, 4):
        tx = x + w * (sec * 1000) / window_ms
        parts.append(f'<line x1="{tx:.1f}" y1="{y - 3}" x2="{tx:.1f}" y2="{y + 3}" stroke="#d0d5dd" stroke-width="1"/>')
        parts.append(f'<text x="{tx:.1f}" y="{y + 15}" text-anchor="middle" font-family="Arial" font-size="9" fill="{GRAY}">{sec}s</text>')
    for r in reads or []:
        cx = x + w * r["ms"] / window_ms
        if cx > x + w:
            continue
        parts.append(f'<circle cx="{cx:.1f}" cy="{y}" r="3.2" fill="{GREEN}"/>')
    if end_reason in ("eof", "error") and end_ms <= window_ms:
        ex = x + w * end_ms / window_ms
        parts.append(f'<line x1="{ex - 4}" y1="{y - 4}" x2="{ex + 4}" y2="{y + 4}" stroke="{RED}" stroke-width="2.4"/>')
        parts.append(f'<line x1="{ex - 4}" y1="{y + 4}" x2="{ex + 4}" y2="{y - 4}" stroke="{RED}" stroke-width="2.4"/>')


def classify(res):
    if res["first_byte_ms"] < 0 or res["total_bytes"] == 0:
        return "nothing arrived", RED
    if res["end_reason"] in ("eof", "error"):
        return "stream killed", RED
    reads = res["reads"]
    if len(reads) <= 2:
        return "burst, not incremental", ORANGE
    gaps = [reads[i + 1]["ms"] - reads[i]["ms"] for i in range(len(reads) - 1)]
    big = [g for g in gaps if g > 3500]
    if len(reads) >= 4 and len(big) <= 1:
        return "incremental", GREEN
    return "deferred chunks", ORANGE


MATRIX_SCENARIOS = [
    ("matrix-direct.json", "direct, correct handler"),
    ("matrix-nginx-buffered.json", "nginx defaults, proxy_buffering on"),
    ("matrix-nginx-xaccel.json", "nginx buffering on + X-Accel-Buffering: no"),
    ("matrix-nginx-unbuffered.json", "nginx proxy_buffering off"),
    ("matrix-nginx-legacy.json", "nginx HTTP/1.0 upstream (tutorial config)"),
    ("matrix-nginx-legacy-unbuffered.json", "nginx HTTP/1.0 upstream + buffering off"),
    ("matrix-nginx-gzip.json", "nginx gzip on, buffering on"),
    ("matrix-gzip-naive.json", "Go gzip middleware without Flush"),
    ("matrix-gzip-aware.json", "Go gzip middleware with Flush + Unwrap"),
    ("matrix-write-timeout.json", "WriteTimeout 5s, correct handler"),
    ("matrix-write-timeout-naive.json", "WriteTimeout 5s, naive handler"),
]


def render_matrix():
    rows = []
    for fname, label in MATRIX_SCENARIOS:
        try:
            rows.append((label, load(fname)))
        except FileNotFoundError:
            print("missing", fname)
            return
    window_ms = max(max((r["duration_ms"] for _, r in rows)), 12000)

    width, row_h, top, left = 980, 54, 96, 300
    height = top + row_h * len(rows) + 78
    parts = header(width, height, "What the client actually receives, per infrastructure setup",
                   "Each green dot is bytes arriving within a 12 s window; red X = connection died. nginx 1.27.5, Go 1.25, measured in the companion Docker lab")
    for i, (label, res) in enumerate(rows):
        y = top + i * row_h + 20
        verdict, color = classify(res)
        parts.append(f'<text x="{left - 12}" y="{y + 4}" text-anchor="end" font-family="Arial" font-size="12" fill="{INK}">{esc(label)}</text>')
        scenario_row(parts, left, y, width - left - 130, window_ms, res["reads"], res["end_reason"], res["end_ms"])
        parts.append(f'<text x="{width - 120}" y="{y + 4}" font-family="Arial" font-size="11" font-weight="700" fill="{color}">{esc(verdict)}</text>')
    parts.append("</svg>")
    with open(os.path.join(RESULTS, "sse-delivery-timeline.svg"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))

    # mobile variant: vertical composition, label above each strip
    mw, mrow_h, mtop, mleft = 375, 74, 96, 16
    mheight = mtop + mrow_h * len(rows) + 30
    mparts = header(mw, mheight, "What the client receives",
                    "green dot = bytes arrived, red X = connection died")
    strip_w = mw - mleft - 32
    for i, (label, res) in enumerate(rows):
        y = mtop + i * mrow_h
        verdict, color = classify(res)
        mparts.append(f'<text x="{mleft}" y="{y}" font-family="Arial" font-size="11" fill="{INK}">{esc(label)}</text>')
        mparts.append(f'<text x="{mw - 16}" y="{y}" text-anchor="end" font-family="Arial" font-size="10" font-weight="700" fill="{color}">{esc(verdict)}</text>')
        scenario_row(mparts, mleft, y + 18, strip_w, window_ms, res["reads"], res["end_reason"], res["end_ms"])
    mparts.append("</svg>")
    with open(os.path.join(RESULTS, "sse-delivery-timeline-mobile.svg"), "w", encoding="utf-8") as f:
        f.write("\n".join(mparts))
    print("wrote sse-delivery-timeline svgs")


def render_churn():
    correct = load("churn-correct.json")
    naive = load("churn-naive.json")
    rows = [
        ("correct handler", correct["goroutines_before"], correct["goroutines_after"],
         correct.get("heap_bytes_before"), correct.get("heap_bytes_after")),
        ("naive handler", naive["goroutines_before"], naive["goroutines_after"],
         naive.get("heap_bytes_before"), naive.get("heap_bytes_after")),
    ]
    peak = max(max(b, a) for _, b, a, _, _ in rows) + 4
    width, top = 980, 110
    height = top + 2 * 110 + 60
    measured = correct.get("measured_on", "")
    parts = header(width, height, "Goroutines before and after 30 connect/disconnect cycles",
                   f"Measured {measured} against the same server; the naive handler never watches the request context")
    for i, (label, before, after, hb, ha) in enumerate(rows):
        y = top + i * 110
        bw = int(520 * before / peak)
        aw = int(520 * after / peak)
        leak = after - before
        color = GREEN if leak <= 1 else RED
        parts.append(f'<text x="24" y="{y}" font-family="Arial" font-size="14" font-weight="700" fill="{INK}">{esc(label)}</text>')
        parts.append(f'<rect x="200" y="{y - 14}" width="{bw}" height="18" fill="#98a2b3"/>')
        parts.append(f'<text x="{206 + bw}" y="{y}" font-family="Arial" font-size="12" fill="{GRAY}">before: {before}</text>')
        parts.append(f'<rect x="200" y="{y + 12}" width="{aw}" height="18" fill="{color}"/>')
        parts.append(f'<text x="{206 + aw}" y="{y + 26}" font-family="Arial" font-size="12" font-weight="700" fill="{color}">after: {after} ({leak:+d})</text>')
        if hb and ha:
            d_mb = (ha - hb) / 1e6
            parts.append(f'<text x="200" y="{y + 62}" font-family="Arial" font-size="12" fill="{GRAY}">heap: {hb / 1e6:.2f} MB &rarr; {ha / 1e6:.2f} MB ({d_mb:+.2f} MB retained)</text>')
    parts.append("</svg>")
    with open(os.path.join(RESULTS, "sse-churn-goroutines.svg"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))

    mw, mtop = 375, 100
    mheight = mtop + 2 * 128 + 30
    mparts = header(mw, mheight, "Goroutines after 30 churn cycles", f"measured {measured}")
    for i, (label, before, after, hb, ha) in enumerate(rows):
        y = mtop + i * 128
        bw = int((mw - 140) * before / peak)
        aw = int((mw - 140) * after / peak)
        leak = after - before
        color = GREEN if leak <= 1 else RED
        mparts.append(f'<text x="20" y="{y}" font-family="Arial" font-size="12" font-weight="700" fill="{INK}">{esc(label)}</text>')
        mparts.append(f'<rect x="20" y="{y + 8}" width="{bw}" height="16" fill="#98a2b3"/>')
        mparts.append(f'<text x="{26 + bw}" y="{y + 21}" font-family="Arial" font-size="11" fill="{GRAY}">before: {before}</text>')
        mparts.append(f'<rect x="20" y="{y + 34}" width="{aw}" height="16" fill="{color}"/>')
        mparts.append(f'<text x="{26 + aw}" y="{y + 47}" font-family="Arial" font-size="11" font-weight="700" fill="{color}">after: {after} ({leak:+d})</text>')
    mparts.append("</svg>")
    with open(os.path.join(RESULTS, "sse-churn-goroutines-mobile.svg"), "w", encoding="utf-8") as f:
        f.write("\n".join(mparts))
    print("wrote churn svgs")


def render_slow_consumer():
    res = load("slow-consumer.json")
    samples = res["samples"]
    if not samples:
        print("no slow consumer samples")
        return
    tmax = samples[-1]["t_ms"]
    dmax = max(s["drops"] for s in samples) or 1
    width, top, left, plotw, ploth = 980, 110, 70, 840, 300
    height = top + ploth + 90
    measured = res.get("measured_on", "")
    parts = header(width, height, "A client that stops reading: drops pile up, then eviction",
                   f"Client stalled after 2 s on a 200 events/s stream; server-side counters sampled every 2 s, measured {measured}")

    def xy(s):
        x = left + plotw * s["t_ms"] / tmax
        y = top + ploth - ploth * s["drops"] / dmax
        return x, y

    parts.append(f'<line x1="{left}" y1="{top + ploth}" x2="{left + plotw}" y2="{top + ploth}" stroke="#d0d5dd"/>')
    parts.append(f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + ploth}" stroke="#d0d5dd"/>')
    for sec in range(0, int(tmax / 1000) + 1, 5):
        x = left + plotw * (sec * 1000) / tmax
        parts.append(f'<text x="{x:.0f}" y="{top + ploth + 18}" text-anchor="middle" font-family="Arial" font-size="10" fill="{GRAY}">{sec}s</text>')
    parts.append(f'<text x="{left - 8}" y="{top + ploth}" text-anchor="end" font-family="Arial" font-size="10" fill="{GRAY}">0</text>')
    parts.append(f'<text x="{left - 8}" y="{top + 8}" text-anchor="end" font-family="Arial" font-size="10" fill="{GRAY}">{dmax}</text>')
    parts.append(f'<text x="{left - 8}" y="{top - 8}" text-anchor="end" font-family="Arial" font-size="10" fill="{GRAY}">drops</text>')

    pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (xy(s) for s in samples))
    parts.append(f'<polyline points="{pts}" fill="none" stroke="{ORANGE}" stroke-width="2.4"/>')

    evict = next((s for s in samples if s["evictions"] > 0), None)
    if evict:
        x, _ = xy(evict)
        parts.append(f'<line x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top + ploth}" stroke="{RED}" stroke-width="2" stroke-dasharray="5 4"/>')
        parts.append(f'<text x="{x + 8:.1f}" y="{top + 18}" font-family="Arial" font-size="12" font-weight="700" fill="{RED}">evicted at {evict["t_ms"] / 1000:.1f}s</text>')
    if res.get("conn_closed_by_ms"):
        parts.append(f'<text x="{left}" y="{top + ploth + 44}" font-family="Arial" font-size="12" fill="{INK}">client saw the connection close at {res["conn_closed_by_ms"] / 1000:.1f}s ({esc(res.get("close_error") or "clean EOF")})</text>')
    parts.append("</svg>")
    with open(os.path.join(RESULTS, "sse-slow-consumer.svg"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))

    mw, mtop, mleft, mplotw, mploth = 375, 110, 44, 300, 260
    mheight = mtop + mploth + 90
    mparts = header(mw, mheight, "Slow consumer: drops then eviction", f"measured {measured}")

    def mxy(s):
        x = mleft + mplotw * s["t_ms"] / tmax
        y = mtop + mploth - mploth * s["drops"] / dmax
        return x, y

    mparts.append(f'<line x1="{mleft}" y1="{mtop + mploth}" x2="{mleft + mplotw}" y2="{mtop + mploth}" stroke="#d0d5dd"/>')
    mparts.append(f'<line x1="{mleft}" y1="{mtop}" x2="{mleft}" y2="{mtop + mploth}" stroke="#d0d5dd"/>')
    mpts = " ".join(f"{x:.1f},{y:.1f}" for x, y in (mxy(s) for s in samples))
    mparts.append(f'<polyline points="{mpts}" fill="none" stroke="{ORANGE}" stroke-width="2.2"/>')
    if evict:
        x, _ = mxy(evict)
        mparts.append(f'<line x1="{x:.1f}" y1="{mtop}" x2="{x:.1f}" y2="{mtop + mploth}" stroke="{RED}" stroke-width="2" stroke-dasharray="5 4"/>')
        mparts.append(f'<text x="{min(x + 6, mw - 150):.1f}" y="{mtop + 16}" font-family="Arial" font-size="11" font-weight="700" fill="{RED}">evicted {evict["t_ms"] / 1000:.1f}s</text>')
    mparts.append(f'<text x="{mleft}" y="{mtop + mploth + 22}" font-family="Arial" font-size="10" fill="{GRAY}">0s</text>')
    mparts.append(f'<text x="{mleft + mplotw}" y="{mtop + mploth + 22}" text-anchor="end" font-family="Arial" font-size="10" fill="{GRAY}">{tmax / 1000:.0f}s</text>')
    mparts.append("</svg>")
    with open(os.path.join(RESULTS, "sse-slow-consumer-mobile.svg"), "w", encoding="utf-8") as f:
        f.write("\n".join(mparts))
    print("wrote slow consumer svgs")



def render_conncost():
    data = load("conncost.json")
    levels = data["levels"]
    peak_mb = max(lv["heap_bytes_total"] for lv in levels) / 1e6
    measured = data.get("measured_on", "")
    width, top, rowh = 980, 110, 74
    height = top + len(levels) * rowh + 60
    parts = header(width, height, "What one idle SSE connection costs the server",
                   f"Measured {measured}: concurrent connections held against the correct handler, heap after GC")
    for i, lv in enumerate(levels):
        y = top + i * rowh
        mb = lv["heap_bytes_total"] / 1e6
        bw = int(560 * mb / peak_mb)
        kbpc = lv["heap_per_conn_bytes"] / 1024
        gpc = lv["goroutines_delta"] / lv["connections"] if lv["connections"] else 0
        parts.append(f'<text x="24" y="{y}" font-family="Arial" font-size="14" font-weight="700" fill="{INK}">{lv["connections"]:,} connections</text>')
        parts.append(f'<rect x="220" y="{y - 14}" width="{bw}" height="20" fill="#155eef"/>')
        parts.append(f'<text x="{226 + bw}" y="{y + 1}" font-family="Arial" font-size="12" font-weight="700" fill="#155eef">{mb:.1f} MB</text>')
        parts.append(f'<text x="220" y="{y + 34}" font-family="Arial" font-size="12" fill="{GRAY}">{kbpc:.1f} KB per connection &middot; {gpc:.1f} goroutines per connection</text>')
    parts.append("</svg>")
    with open(os.path.join(RESULTS, "sse-connection-cost.svg"), "w", encoding="utf-8") as f:
        f.write("\n".join(parts))

    mw, mtop, mrowh = 375, 100, 84
    mheight = mtop + len(levels) * mrowh + 30
    mparts = header(mw, mheight, "Cost per SSE connection", f"measured {measured}")
    for i, lv in enumerate(levels):
        y = mtop + i * mrowh
        mb = lv["heap_bytes_total"] / 1e6
        bw = int((mw - 120) * mb / peak_mb)
        kbpc = lv["heap_per_conn_bytes"] / 1024
        gpc = lv["goroutines_delta"] / lv["connections"] if lv["connections"] else 0
        mparts.append(f'<text x="20" y="{y}" font-family="Arial" font-size="12" font-weight="700" fill="{INK}">{lv["connections"]:,} connections</text>')
        mparts.append(f'<rect x="20" y="{y + 8}" width="{bw}" height="16" fill="#155eef"/>')
        mparts.append(f'<text x="{26 + bw}" y="{y + 21}" font-family="Arial" font-size="11" font-weight="700" fill="#155eef">{mb:.1f} MB</text>')
        mparts.append(f'<text x="20" y="{y + 48}" font-family="Arial" font-size="11" fill="{GRAY}">{kbpc:.1f} KB/conn &middot; {gpc:.1f} goroutines/conn</text>')
    mparts.append("</svg>")
    with open(os.path.join(RESULTS, "sse-connection-cost-mobile.svg"), "w", encoding="utf-8") as f:
        f.write("\n".join(mparts))
    print("wrote conncost svgs")

if __name__ == "__main__":
    render_matrix()
    render_churn()
    render_slow_consumer()
    render_conncost()
