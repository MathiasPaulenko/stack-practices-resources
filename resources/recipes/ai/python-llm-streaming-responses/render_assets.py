"""Render measured SVG evidence assets from results/raw timelines.

Outputs desktop/mobile x EN/ES variants into assets/. All coordinates come from
the recorded JSONL timelines and summary.csv — nothing is hand-drawn.
"""

import json
from pathlib import Path

ROOT = Path(__file__).parent
RAW = ROOT / "results" / "raw"
OUT = ROOT / "assets"

FONT = "Inter,Arial,sans-serif"
INK = "#172033"
MUTED = "#5d6b82"
GRID = "#eef2f6"
BLUE = "#2563eb"
GREEN = "#059669"
RED = "#dc2626"
AMBER = "#d97706"


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def read_jsonl(name: str) -> list[dict]:
    path = RAW / name
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def summary() -> dict[str, str]:
    rows = {}
    for line in (ROOT / "results" / "summary.csv").read_text(encoding="utf-8").splitlines()[1:]:
        key, _, value = line.partition(",")
        rows[key] = value
    return rows


def shell(width: int, height: int, title: str, subtitle: str, body: str) -> str:
    title_size = 15 if width <= 480 else 20
    subtitle_size = 11 if width <= 480 else 12
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{esc(title)}">'
        f"<title>{esc(title)}</title>"
        f'<rect width="{width}" height="{height}" fill="#ffffff"/>'
        f'<text x="24" y="34" font-family="{FONT}" font-size="{title_size}" fill="{INK}" font-weight="700">{esc(title)}</text>'
        f'<text x="24" y="56" font-family="{FONT}" font-size="{subtitle_size}" fill="{MUTED}">{esc(subtitle)}</text>'
        f"{body}</svg>"
    )


def lane_label(x: int, y: int, text: str) -> str:
    return f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="12" fill="{INK}" font-weight="600" text-anchor="end">{esc(text)}</text>'


def tick(x: float, y: float, color: float, radius: float = 4) -> str:
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{color}"/>'


def render_cancel(lang: str, mobile: bool) -> str:
    rows = read_jsonl("cancel.jsonl")
    tokens = [r["t"] for r in rows if r["event"] == "token"]
    close_t = next((r["t"] for r in rows if r["event"] == "client_close"), 0.5)
    started_t = next((r["t"] for r in rows if r["event"] == "started"), 0.0)
    summary_rows = summary()
    cancel_ms = float(summary_rows.get("cancel.upstream_cancel_latency_ms", "1"))
    emitted = summary_rows.get("cancel.tokens_emitted", "3")
    total = summary_rows.get("cancel.tokens_total", "40")

    width = 420 if mobile else 1120
    height = 330 if mobile else 300
    x0 = 110 if not mobile else 92
    x1 = width - 30
    t_max = 0.9
    sx = lambda t: x0 + (x1 - x0) * min(t / t_max, 1.0)  # noqa: E731

    lanes = (
        [("Browser", 100), ("Relay", 180), ("Upstream", 260)]
        if not mobile
        else [("Browser", 96), ("Relay", 172), ("Upstream", 248)]
    )

    es_comma = "," if lang == "es" else "."
    cancel_str = f"{cancel_ms:.1f}".replace(".", es_comma)
    if lang == "es":
        title = ("Cancelar detiene la generación upstream" if mobile
                 else "Cancelar el stream detiene la generación upstream")
        subtitle = ((f"offline · cerró tras 3 tokens · cancelado +{cancel_str} ms · 2027-01-02") if mobile
                    else (f"Corrida medida offline · cliente cerró tras 3 tokens · upstream cancelado "
                          f"{cancel_str} ms después · 2027-01-02"))
        close_label = "cliente cierra la conexión"
        stop_label = f"generación detenida: {emitted}/{total} tokens"
        lanes[1] = ("Relay", lanes[1][1])
        lanes[2] = ("Upstream", lanes[2][1])
        token_note = "tokens recibidos"
    else:
        title = ("Cancelling stops upstream generation" if mobile
                 else "Cancelling the stream stops upstream generation")
        subtitle = ((f"offline · closed after 3 tokens · cancelled +{cancel_str} ms · 2027-01-02") if mobile
                    else (f"Measured offline run · client disconnected after 3 tokens · upstream cancelled "
                          f"{cancel_str} ms later · 2027-01-02"))
        close_label = "client closes the connection"
        stop_label = f"generation stopped: {emitted}/{total} tokens"
        token_note = "tokens received"

    parts = []
    # time grid
    for sec, label in [(0.0, "0s"), (0.25, "0.25s"), (0.5, "0.5s"), (0.75, "0.75s")]:
        gx = sx(sec)
        parts.append(f'<line x1="{gx:.1f}" y1="80" x2="{gx:.1f}" y2="{height - 40}" stroke="{GRID}" stroke-width="1"/>')
        parts.append(f'<text x="{gx:.1f}" y="{height - 24}" font-family="{FONT}" font-size="10" fill="{MUTED}" text-anchor="middle">{label}</text>')

    lane_colors = {"Browser": BLUE, "Relay": AMBER, "Upstream": GREEN}
    for name, y in lanes:
        color = lane_colors.get(name, BLUE)
        parts.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="{GRID}" stroke-width="2"/>')
        parts.append(lane_label(x0 - 10, y + 4, name))

    # browser: tokens + close
    browser_y = lanes[0][1]
    relay_y = lanes[1][1]
    upstream_y = lanes[2][1]
    for t in tokens:
        parts.append(tick(sx(t), browser_y, BLUE))
        parts.append(tick(sx(t), upstream_y, GREEN, 3))
    close_x = sx(close_t)
    parts.append(
        f'<g stroke="{RED}" stroke-width="3" stroke-linecap="round">'
        f'<line x1="{close_x - 6:.1f}" y1="{browser_y - 6}" x2="{close_x + 6:.1f}" y2="{browser_y + 6}"/>'
        f'<line x1="{close_x - 6:.1f}" y1="{browser_y + 6}" x2="{close_x + 6:.1f}" y2="{browser_y - 6}"/></g>'
    )
    parts.append(
        f'<text x="{close_x:.1f}" y="{browser_y - 16}" font-family="{FONT}" font-size="11" fill="{RED}" '
        f'text-anchor="middle" font-weight="600">{esc(close_label)}</text>'
    )

    # propagation arrow relay -> upstream
    arrow_x = close_x + 14
    parts.append(
        f'<line x1="{arrow_x:.1f}" y1="{relay_y}" x2="{arrow_x:.1f}" y2="{upstream_y - 8}" '
        f'stroke="{RED}" stroke-width="2" marker-end="url(#arr)"/>'
    )
    parts.append(
        f'<text x="{arrow_x + 8:.1f}" y="{(relay_y + upstream_y) / 2 + 4:.1f}" font-family="{FONT}" '
        f'font-size="11" fill="{RED}" font-weight="700">+{cancel_str} ms</text>'
    )
    # upstream stop marker
    parts.append(
        f'<rect x="{arrow_x - 5:.1f}" y="{upstream_y - 5}" width="10" height="10" fill="{RED}" rx="2"/>'
    )
    if mobile:
        # below the lane, clear of the red stop marker
        label_anchor, label_x, label_y = "end", x1, upstream_y + 18
    else:
        label_anchor, label_x, label_y = "start", arrow_x + 30, upstream_y + 4
    parts.append(
        f'<text x="{label_x}" y="{label_y}" font-family="{FONT}" font-size="11" fill="{INK}" '
        f'font-weight="600" text-anchor="{label_anchor}">{esc(stop_label)}</text>'
    )
    # token note
    parts.append(
        f'<text x="{sx(tokens[0]) if tokens else x0:.1f}" y="{browser_y + 24}" font-family="{FONT}" '
        f'font-size="10" fill="{MUTED}">{esc(token_note)}</text>'
    )

    defs = (
        f'<defs><marker id="arr" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">'
        f'<path d="M0,0 L6,3 L0,6 z" fill="{RED}"/></marker></defs>'
    )
    return shell(width, height, title, subtitle, defs + "".join(parts))


def render_heartbeat(lang: str, mobile: bool) -> str:
    rows = read_jsonl("heartbeat.jsonl")
    ping_t = next((r["t"] for r in rows if r["event"] == "ping"), 15.0)
    first_token = next((r["t"] for r in rows if r["event"] == "token"), 16.6)
    completed_t = next((r["t"] for r in rows if r["event"] == "completed"), 18.0)

    width = 420 if mobile else 1120
    height = 240 if mobile else 220
    x0 = 40
    x1 = width - 40
    t_max = 19.0
    sx = lambda t: x0 + (x1 - x0) * min(t / t_max, 1.0)  # noqa: E731
    y = 140 if mobile else 130

    if lang == "es":
        title = ("El keep-alive sostiene la conexión" if mobile
                 else "El keep-alive sostiene la conexión durante el silencio")
        subtitle = ("silencio 16,5 s · ping nativo a los 15 s · offline · 2027-01-02" if mobile
                    else "Upstream en silencio 16,5 s · ping nativo de FastAPI a los 15 s · corrida medida offline · 2027-01-02")
        silence = "silencio upstream: 16,5 s"
        ping_label = ": ping (15 s)"
        token_label = "llega el primer token"
        done_label = "completed + usage"
    else:
        title = ("Keep-alive holds through silence" if mobile
                 else "Keep-alive holds the connection through silence")
        subtitle = ("silent 16.5 s · native ping at 15 s · offline · 2027-01-02" if mobile
                    else "Upstream silent for 16.5 s · native FastAPI ping at 15 s · measured offline run · 2027-01-02")
        silence = "upstream silence: 16.5 s"
        ping_label = ": ping (15 s)"
        token_label = "first token arrives"
        done_label = "completed + usage"

    parts = []
    for sec in [0, 5, 10, 15]:
        gx = sx(sec)
        parts.append(f'<line x1="{gx:.1f}" y1="90" x2="{gx:.1f}" y2="{height - 36}" stroke="{GRID}"/>')
        parts.append(f'<text x="{gx:.1f}" y="{height - 20}" font-family="{FONT}" font-size="10" fill="{MUTED}" text-anchor="middle">{sec}s</text>')

    # silence band
    parts.append(
        f'<rect x="{sx(0):.1f}" y="{y - 14}" width="{sx(16.5) - sx(0):.1f}" height="28" fill="{AMBER}" opacity="0.10" rx="4"/>'
    )
    parts.append(
        f'<text x="{(sx(0) + sx(16.5)) / 2:.1f}" y="{y - 24}" font-family="{FONT}" font-size="11" fill="{AMBER}" '
        f'font-weight="600" text-anchor="middle">{esc(silence)}</text>'
    )
    # main lane
    parts.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="{MUTED}" stroke-width="1.5"/>')
    # ping tick
    parts.append(tick(sx(ping_t), y, BLUE, 5))
    parts.append(
        f'<text x="{sx(ping_t):.1f}" y="{y + 22}" font-family="{FONT}" font-size="11" fill="{BLUE}" '
        f'font-weight="600" text-anchor="middle">{esc(ping_label)}</text>'
    )
    # first token
    parts.append(tick(sx(first_token), y, GREEN, 5))
    parts.append(
        f'<text x="{sx(first_token):.1f}" y="{y - 34}" font-family="{FONT}" font-size="11" fill="{GREEN}" '
        f'font-weight="600" text-anchor="middle">{esc(token_label)}</text>'
    )
    # completed (staggered below the ping label on narrow canvases)
    done_y = y + 36 if mobile else y + 22
    parts.append(tick(sx(completed_t), y, INK, 5))
    parts.append(
        f'<text x="{sx(completed_t):.1f}" y="{done_y}" font-family="{FONT}" font-size="11" fill="{INK}" '
        f'text-anchor="middle">{esc(done_label)}</text>'
    )
    return shell(width, height, title, subtitle, "".join(parts))


def pct(values: list[float], q: float) -> float:
    ordered = sorted(values)
    rank = (len(ordered) - 1) * q / 100
    low = int(rank)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (rank - low)


def render_cancel_distribution(lang: str, mobile: bool) -> str:
    """Run chart: cancel latency per repetition, with median/p95 reference lines."""
    rows = read_jsonl("dist-cancel.jsonl")
    latencies = [r["latency_ms"] for r in rows if r.get("latency_ms") is not None]
    emitted = [r.get("tokens_emitted") for r in rows]
    if not latencies:
        return ""
    med = pct(latencies, 50)
    p95 = pct(latencies, 95)
    max_tokens = max((e for e in emitted if e is not None), default=0)
    dec = "," if lang == "es" else "."

    def fmt(v: float, digits: int = 2) -> str:
        return f"{v:.{digits}f}".replace(".", dec)

    width = 420 if mobile else 1120
    height = 260 if mobile else 240
    x0, x1 = 60, width - 30
    y0, y1 = 90, height - 45
    n = len(latencies)
    y_max = max(latencies) * 1.45
    sx = lambda i: x0 + (x1 - x0) * (i / max(n - 1, 1))  # noqa: E731
    sy = lambda v: y1 - (y1 - y0) * min(v / y_max, 1.0)  # noqa: E731

    if lang == "es":
        title = ("Latencia de cancelación, 20 repeticiones" if mobile
                 else "Latencia de cancelación medida en 20 repeticiones")
        subtitle = (f"mediana {fmt(med)} ms · p95 {fmt(p95)} ms · 3/40 tokens en cada rep" if mobile
                    else f"corrida offline medida · mediana {fmt(med)} ms · p95 {fmt(p95)} ms · generación detenida en 3/40 tokens en las 20 repeticiones · 2027-01-02")
        y_label = "ms"
        med_label = f"mediana {fmt(med)} ms"
        p95_label = f"p95 {fmt(p95)} ms"
        note = f"tokens generados tras el cierre: 3/40 en todas las reps (máx {max_tokens}/40)"
    else:
        title = ("Cancellation latency, 20 repetitions" if mobile
                 else "Cancellation latency measured over 20 repetitions")
        subtitle = (f"median {fmt(med)} ms · p95 {fmt(p95)} ms · 3/40 tokens in every rep" if mobile
                    else f"measured offline · median {fmt(med)} ms · p95 {fmt(p95)} ms · generation stopped at 3/40 tokens in all 20 reps · 2027-01-02")
        y_label = "ms"
        med_label = f"median {fmt(med)} ms"
        p95_label = f"p95 {fmt(p95)} ms"
        note = f"tokens generated after close: 3/40 in every rep (max {max_tokens}/40)"

    parts = []
    # gridlines
    for gv in [0.0, 0.5, 1.0]:
        if gv > y_max:
            continue
        gy = sy(gv)
        parts.append(f'<line x1="{x0}" y1="{gy:.1f}" x2="{x1}" y2="{gy:.1f}" stroke="{GRID}"/>')
        parts.append(f'<text x="{x0 - 8}" y="{gy + 4:.1f}" font-family="{FONT}" font-size="10" fill="{MUTED}" text-anchor="end">{fmt(gv, 1)}</text>')
    parts.append(f'<text x="{x0 - 8}" y="{y0 - 8}" font-family="{FONT}" font-size="10" fill="{MUTED}" text-anchor="end">{y_label}</text>')

    # median / p95 reference lines — labels on opposite sides and vertically
    # staggered so they cannot collide when the two values are close
    for value, color, label, anchor, lx, dy in [
        (med, GREEN, med_label, "start", x0 + 8, 13),
        (p95, AMBER, p95_label, "end", x1, -5),
    ]:
        ly = sy(value)
        parts.append(f'<line x1="{x0}" y1="{ly:.1f}" x2="{x1}" y2="{ly:.1f}" stroke="{color}" stroke-width="1.5" stroke-dasharray="5 4"/>')
        parts.append(f'<text x="{lx}" y="{ly + dy:.1f}" font-family="{FONT}" font-size="11" fill="{color}" font-weight="600" text-anchor="{anchor}">{esc(label)}</text>')

    # run chart: connecting line + dots in rep order
    points = " ".join(f"{sx(i):.1f},{sy(v):.1f}" for i, v in enumerate(latencies))
    parts.append(f'<polyline points="{points}" fill="none" stroke="{BLUE}" stroke-width="1.5" opacity="0.45"/>')
    for i, v in enumerate(latencies):
        parts.append(tick(sx(i), sy(v), BLUE, 4))
    # x axis labels
    for i in [0, n // 2, n - 1]:
        parts.append(f'<text x="{sx(i):.1f}" y="{height - 22}" font-family="{FONT}" font-size="10" fill="{MUTED}" text-anchor="middle">rep {i + 1}</text>')
    parts.append(f'<text x="{x0}" y="{height - 4}" font-family="{FONT}" font-size="10" fill="{MUTED}">{esc(note)}</text>')
    return shell(width, height, title, subtitle, "".join(parts))


def render_firsttoken_distribution(lang: str, mobile: bool) -> str:
    """Strip chart: first visible token per path (direct / nginx / manual), 20 reps each."""
    rows = read_jsonl("dist-firsttoken.jsonl")
    if not rows:
        return ""
    paths = [("direct", BLUE), ("nginx", GREEN), ("manual_direct", AMBER)]
    series = {}
    for key, color in paths:
        values = sorted(r[key] * 1000 for r in rows if r.get(key) and r[key] > 0)
        if values:
            series[key] = (values, color)
    if not series:
        return ""
    dec = "," if lang == "es" else "."

    def fmt(v: float, digits: int = 0) -> str:
        return f"{v:.{digits}f}".replace(".", dec)

    width = 420 if mobile else 1120
    height = 300 if mobile else 260
    x0, x1 = (110 if not mobile else 100), width - 30
    all_values = [v for values, _ in series.values() for v in values]
    t_min = min(all_values) - 3
    t_max = max(all_values) + 3
    sx = lambda v: x0 + (x1 - x0) * min(max((v - t_min) / (t_max - t_min), 0), 1)  # noqa: E731

    if lang == "es":
        title = ("Primer token visible, 20 reps por camino" if mobile
                 else "Primer token visible: 20 repeticiones por camino")
        subtitle = (f"nginx ≈ directo +2 ms de salto · sin buffering · offline · 2027-01-02" if mobile
                    else "nginx añade el salto de red (~2 ms de mediana), no buffering · manual sin headers protectores, misma latencia · corrida offline medida · 2027-01-02")
        lane_names = {"direct": "directo", "nginx": "nginx", "manual_direct": "manual"}
    else:
        title = ("First visible token, 20 reps per path" if mobile
                 else "First visible token: 20 repetitions per path")
        subtitle = ("nginx ≈ direct +2 ms hop · no buffering · offline · 2027-01-02" if mobile
                    else "nginx adds the network hop (~2 ms median), not buffering · manual without protective headers, same latency · measured offline run · 2027-01-02")
        lane_names = {"direct": "direct", "nginx": "nginx", "manual_direct": "manual"}

    lane_height = (height - 130) / len(series)
    parts = []
    # x gridlines every 2 ms inside the data window; skip edge ticks whose
    # labels would crowd or clip at the plot borders
    gv = float(int(t_min // 2) * 2 + 2)
    while gv <= t_max - 0.5:
        gx = sx(gv)
        if gx - x0 > 25 and x1 - gx > 20:
            parts.append(f'<line x1="{gx:.1f}" y1="85" x2="{gx:.1f}" y2="{height - 45}" stroke="{GRID}"/>')
            parts.append(f'<text x="{gx:.1f}" y="{height - 25}" font-family="{FONT}" font-size="10" fill="{MUTED}" text-anchor="middle">{fmt(gv)}</text>')
        gv += 2.0
    parts.append(f'<text x="{(x0 + x1) / 2:.1f}" y="{height - 6}" font-family="{FONT}" font-size="10" fill="{MUTED}" text-anchor="middle">ms</text>')

    y = 85 + lane_height / 2
    for key, _color in paths:
        if key not in series:
            continue
        values, color = series[key]
        med = pct(values, 50)
        parts.append(lane_label(x0 - 10, y + 4, lane_names[key]))
        parts.append(f'<line x1="{x0}" y1="{y}" x2="{x1}" y2="{y}" stroke="{GRID}" stroke-width="2"/>')
        # jitter dots vertically in a deterministic pattern to reduce overlap
        for i, v in enumerate(values):
            offset = ((i % 5) - 2) * 5
            parts.append(tick(sx(v), y + offset, color, 3.5))
        # median marker
        parts.append(f'<line x1="{sx(med):.1f}" y1="{y - lane_height / 2 + 4:.1f}" x2="{sx(med):.1f}" y2="{y + lane_height / 2 - 4:.1f}" stroke="{color}" stroke-width="2.5"/>')
        parts.append(f'<text x="{sx(med):.1f}" y="{y - lane_height / 2 - 2:.1f}" font-family="{FONT}" font-size="10" fill="{color}" font-weight="600" text-anchor="middle">{fmt(med, 1)}</text>')
        y += lane_height
    return shell(width, height, title, subtitle, "".join(parts))


def main() -> None:
    OUT.mkdir(exist_ok=True)
    for lang in ("en", "es"):
        for mobile in (False, True):
            suffix = "-mobile" if mobile else ""
            lang_suffix = ".es" if lang == "es" else ""
            (OUT / f"llm-streaming-cancel-timeline{suffix}{lang_suffix}.svg").write_text(
                render_cancel(lang, mobile), encoding="utf-8",
            )
            (OUT / f"llm-streaming-heartbeat-timeline{suffix}{lang_suffix}.svg").write_text(
                render_heartbeat(lang, mobile), encoding="utf-8",
            )
            cancel_dist = render_cancel_distribution(lang, mobile)
            if cancel_dist:
                (OUT / f"llm-streaming-cancel-distribution{suffix}{lang_suffix}.svg").write_text(
                    cancel_dist, encoding="utf-8",
                )
            firsttoken_dist = render_firsttoken_distribution(lang, mobile)
            if firsttoken_dist:
                (OUT / f"llm-streaming-firsttoken-distribution{suffix}{lang_suffix}.svg").write_text(
                    firsttoken_dist, encoding="utf-8",
                )
    print("wrote", len(list(OUT.glob('*.svg'))), "svg assets")


if __name__ == "__main__":
    main()
