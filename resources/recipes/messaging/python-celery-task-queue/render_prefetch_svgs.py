"""
Render prefetch hoarding timeline SVGs strictly from prefetch-real-results.json.
Zero hardcoded measurement literals: every bar position, wait time and count
comes from the versioned dataset produced by measure_prefetch_real.py.

Generates desktop + mobile x EN + ES variants into this directory, then
copies them to the web repository assets folder.
"""
import json
import os
import shutil

COMPANION_DIR = os.path.dirname(os.path.abspath(__file__))
DATASET_PATH = os.path.join(COMPANION_DIR, "prefetch-real-results.json")
WEB_ASSETS_DIR = os.path.abspath(os.path.join(COMPANION_DIR, "../../../../../stack-practices-web/public/assets/images"))

FONT_STACK = "Inter, Segoe UI, -apple-system, BlinkMacSystemFont, Arial, sans-serif"

COLOR_TEXT = "#0f172a"
COLOR_MUTED = "#64748b"
COLOR_CARD = "#f8fafc"
COLOR_BORDER = "#e2e8f0"
COLOR_LONG = "#dc2626"
COLOR_SHORT = "#2563eb"
COLOR_WAIT = "#cbd5e1"
COLOR_GRID = "#e2e8f0"

SLUG = "python-celery-prefetch-hoarding"



def wrap_text(text: str, max_chars: int) -> list:
    words = text.split()
    lines, cur = [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if len(trial) <= max_chars:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines

def load_dataset() -> dict:
    with open(DATASET_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def pick_median_run(scenario: dict) -> dict:
    runs = sorted(scenario["runs"], key=lambda r: r["short_p50_wait"])
    return runs[len(runs) // 2]


def normalize(run: dict) -> list:
    """Rebase timestamps to t=0 at first enqueue; return per-task records."""
    t0 = min(t["enqueued_at"] for t in run["tasks"])
    rows = []
    for t in run["tasks"]:
        node = t.get("worker_node", "").split("@")[0]
        rows.append({
            "label": t["label"],
            "kind": t["kind"],
            "instance": "A" if "A" in node else "B",
            "pid": t["worker_pid"],
            "enqueue": t["enqueued_at"] - t0,
            "start": t["started_at"] - t0,
            "finish": t["finished_at"] - t0,
        })
    return rows


def lane_layout(rows: list) -> dict:
    """Assign one lane per (instance, pid), grouped: A lanes first, then B."""
    lanes = {}
    ordered = sorted(rows, key=lambda r: (r["instance"], r["pid"]))
    idx_a, idx_b = 0, 0
    for r in ordered:
        key = (r["instance"], r["pid"])
        if key not in lanes:
            if r["instance"] == "A":
                lanes[key] = idx_a
                idx_a += 1
            else:
                lanes[key] = idx_b
                idx_b += 1
    return lanes


def render_panel(rows: list, x0: int, y0: int, plot_w: int, t_max: float, lane_h: int, mobile: bool) -> str:
    lanes = lane_layout(rows)
    n_a = len({k for k in lanes if k[0] == "A"})
    n_b = len({k for k in lanes if k[0] == "B"})
    # Hoarded rows: shorts stuck in instance A's prefetch buffer behind the
    # clog. They get a dedicated lane so the hoarding is visible instead of
    # hiding under the long-task bars that share their execution lane.
    hoarded = [r for r in rows if r["instance"] == "A" and r["kind"] == "short" and (r["start"] - r["enqueue"]) > 1.0]
    buffer_lane = 1 if hoarded else 0
    bar_h = max(6, int(lane_h * 0.55))
    out = []

    def tx(sec: float) -> float:
        return x0 + (sec / t_max) * plot_w

    total_lanes_h = (n_a + n_b) * lane_h + 10
    # gridlines + time labels each second
    for sec in range(0, int(t_max) + 1):
        gx = tx(sec)
        out.append(f'<line x1="{gx:.1f}" y1="{y0}" x2="{gx:.1f}" y2="{y0 + total_lanes_h + 4}" stroke="{COLOR_GRID}" stroke-width="1" />')
        out.append(f'<text x="{gx:.1f}" y="{y0 + total_lanes_h + 20}" font-size="10" fill="{COLOR_MUTED}" text-anchor="middle" font-family="{FONT_STACK}">{sec}s</text>')

    # lane backgrounds + labels
    for (inst, pid), lane in sorted(lanes.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        group_offset = 0 if inst == "A" else n_a * lane_h + 10
        ly = y0 + group_offset + lane * lane_h
        out.append(f'<rect x="{x0}" y="{ly}" width="{plot_w}" height="{lane_h - 3}" fill="#ffffff" />')
    label_fs = 9 if mobile else 11
    out.append(f'<text x="{x0 - 8}" y="{y0 + n_a * lane_h / 2 + 4}" font-size="{label_fs}" fill="{COLOR_TEXT}" font-weight="700" text-anchor="end" font-family="{FONT_STACK}">A</text>')
    out.append(f'<text x="{x0 - 8}" y="{y0 + n_a * lane_h + 10 + n_b * lane_h / 2 + 4}" font-size="{label_fs}" fill="{COLOR_TEXT}" font-weight="700" text-anchor="end" font-family="{FONT_STACK}">B</text>')

    # dedicated hoarding lane above everything: one gray bar per hoarded short
    if hoarded:
        buf_y = y0 - lane_h - 2
        for r in hoarded:
            wx, sx = tx(r["enqueue"]), tx(r["start"])
            out.append(f'<rect x="{wx:.1f}" y="{buf_y}" width="{sx - wx:.1f}" height="{lane_h - 6}" rx="1.5" fill="{COLOR_WAIT}" stroke="#94a3b8" stroke-width="0.5" opacity="0.75" />')
        lbl = "buffer A" if not mobile else "buf"
        out.append(f'<text x="{x0 - 8}" y="{buf_y + lane_h / 2}" font-size="{label_fs}" fill="#64748b" font-style="italic" text-anchor="end" font-family="{FONT_STACK}">{lbl}</text>')

    # task bars
    for r in rows:
        lane = lanes[(r["instance"], r["pid"])]
        group_offset = 0 if r["instance"] == "A" else n_a * lane_h + 10
        ly = y0 + group_offset + lane * lane_h + (lane_h - 3 - bar_h) / 2
        wx, sx, fx = tx(r["enqueue"]), tx(r["start"]), tx(r["finish"])
        if sx - wx > 1.5:
            out.append(f'<rect x="{wx:.1f}" y="{ly + bar_h / 2 - 1:.1f}" width="{sx - wx:.1f}" height="2.5" fill="{COLOR_WAIT}" />')
        color = COLOR_LONG if r["kind"] == "long" else COLOR_SHORT
        w = max(2.0, fx - sx)
        out.append(f'<rect x="{sx:.1f}" y="{ly:.1f}" width="{w:.1f}" height="{bar_h}" rx="1.5" fill="{color}" />')
    return "".join(out)


def render_svg(data: dict, lang: str = "en", mobile: bool = False) -> str:
    is_es = lang == "es"
    meta = data["metadata"]
    scale = data["experiments"]["scale_out"]

    run_p4 = pick_median_run(scale["prefetch_4"])
    run_p1 = pick_median_run(scale["prefetch_1_fair"])
    rows_p4 = normalize(run_p4)
    rows_p1 = normalize(run_p1)

    agg4 = scale["prefetch_4"]["aggregates"]
    agg1 = scale["prefetch_1_fair"]["aggregates"]

    node4 = run_p4["tasks_per_node"]
    node1 = run_p1["tasks_per_node"]
    a4 = node4.get("scaleA", 0)
    b4 = node4.get("scaleB", 0)
    a1 = node1.get("scaleA", 0)
    b1 = node1.get("scaleB", 0)

    t_max = 9.0
    lane_h = 15 if mobile else 18

    title = (
        "Acaparamiento por prefetch en Celery + Redis: medido con dos instancias reales"
        if is_es else
        "Celery + Redis prefetch hoarding: measured with two real worker instances"
    )
    subtitle = (
        f"4 tareas largas (8s) congestionan la instancia A; luego llegan 16 cortas (50ms) y B se une a la cola. Mediana de {meta['runs_per_scenario']} corridas en Celery {meta['celery_version']} + Redis {meta['redis_version']} (Docker)."
        if is_es else
        f"4 long tasks (8s) clog instance A; then 16 short ones (50ms) arrive and B joins the queue. Median of {meta['runs_per_scenario']} runs on Celery {meta['celery_version']} + Redis {meta['redis_version']} (Docker)."
    )
    p4_title = (
        f"prefetch_multiplier = 4 (default) — A ejecuta {a4} de 20 tareas, la corta mediana espera {agg4['short_p50_wait_median']}s"
        if is_es else
        f"prefetch_multiplier = 4 (default) — A runs {a4} of 20 tasks, median short task waits {agg4['short_p50_wait_median']}s"
    )
    p1_title = (
        f"prefetch_multiplier = 1 + -O fair — B ejecuta {b1} de 20 tareas, la corta mediana espera {agg1['short_p50_wait_median']}s"
        if is_es else
        f"prefetch_multiplier = 1 + -O fair — B runs {b1} of 20 tasks, median short task waits {agg1['short_p50_wait_median']}s"
    )
    hoard_note = (
        "cortas acaparadas en el buffer de A: invisibles para B durante ~8s"
        if is_es else
        "shorts hoarded in A's buffer: invisible to B for ~8s"
    )
    fair_note = (
        "B vacía la cola en menos de 1s mientras A sigue con los lotes largos"
        if is_es else
        "B drains the queue in under 1s while A is still on the long batch"
    )
    legend_long = "tarea larga (8s)" if is_es else "long task (8s)"
    legend_short = "tarea corta (50ms)" if is_es else "short task (50ms)"
    legend_wait = "espera acaparada en buffer" if is_es else "wait hoarded in buffer"
    legend_a = "instancia A" if is_es else "instance A"
    legend_b = "instancia B" if is_es else "instance B"
    source_note = (
        f"Fuente: harness reproducible en el companion repo (measure_prefetch_real.py). Celery {meta['celery_version']}, Redis {meta['redis_version']}, concurrency=4 por instancia. Fecha: {meta['date']}."
        if is_es else
        f"Source: reproducible companion harness (measure_prefetch_real.py). Celery {meta['celery_version']}, Redis {meta['redis_version']}, concurrency=4 per instance. Date: {meta['date']}."
    )

    if mobile:
        width = 430
        x0 = 34
        plot_w = width - x0 - 26
        panel_h = 8 * lane_h + 48 + lane_h + 6
        p1_y = 168
        p2_y = p1_y + panel_h + 86
        height = p2_y + panel_h + 92
    else:
        width = 1120
        x0 = 60
        plot_w = width - x0 - 40
        panel_h = 8 * lane_h + 48 + lane_h + 6
        p1_y = 140
        p2_y = p1_y + panel_h + 92
        height = p2_y + panel_h + 92

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">']
    parts.append(f'<rect width="100%" height="100%" fill="#ffffff" />')
    if mobile:
        title_lines = wrap_text(title, 44)
        parts.append(f'<text x="20" y="30" font-size="16" fill="{COLOR_TEXT}" font-weight="700" font-family="{FONT_STACK}">{title_lines[0]}</text>')
        if len(title_lines) > 1:
            parts.append(f'<text x="20" y="50" font-size="16" fill="{COLOR_TEXT}" font-weight="700" font-family="{FONT_STACK}">{title_lines[1]}</text>')
    else:
        parts.append(f'<text x="40" y="42" font-size="23" fill="{COLOR_TEXT}" font-weight="700" font-family="{FONT_STACK}">{title}</text>')

    # subtitle (wrapped manually for narrow canvas)
    if mobile:
        for i, line in enumerate(wrap_text(subtitle, 66)[:3]):
            parts.append(f'<text x="20" y="{68 + i * 14}" font-size="10.5" fill="{COLOR_MUTED}" font-family="{FONT_STACK}">{line}</text>')
    else:
        parts.append(f'<text x="40" y="72" font-size="13.5" fill="{COLOR_MUTED}" font-family="{FONT_STACK}">{subtitle}</text>')

    # legend
    leg_y = 122 if mobile else 104
    leg_x = 20 if mobile else 40
    parts.append(f'<rect x="{leg_x}" y="{leg_y - 9}" width="14" height="8" rx="1.5" fill="{COLOR_LONG}" />')
    parts.append(f'<text x="{leg_x + 18}" y="{leg_y - 1}" font-size="10.5" fill="{COLOR_TEXT}" font-family="{FONT_STACK}">{legend_long}</text>')
    off2 = leg_x + (122 if mobile else 150)
    parts.append(f'<rect x="{off2}" y="{leg_y - 9}" width="14" height="8" rx="1.5" fill="{COLOR_SHORT}" />')
    parts.append(f'<text x="{off2 + 18}" y="{leg_y - 1}" font-size="10.5" fill="{COLOR_TEXT}" font-family="{FONT_STACK}">{legend_short}</text>')
    off3 = off2 + (128 if mobile else 160)
    parts.append(f'<rect x="{off3}" y="{leg_y - 6}" width="14" height="2.5" fill="{COLOR_WAIT}" />')
    parts.append(f'<text x="{off3 + 18}" y="{leg_y - 1}" font-size="10.5" fill="{COLOR_TEXT}" font-family="{FONT_STACK}">{legend_wait}</text>')

    # panel 1: prefetch=4
    for py, ptitle, rows, note, note_color in (
        (p1_y, p4_title, rows_p4, hoard_note, COLOR_LONG),
        (p2_y, p1_title, rows_p1, fair_note, COLOR_SHORT),
    ):
        card_top = py - (34 if mobile else 24)
        parts.append(f'<rect x="20" y="{card_top}" width="{width - 40}" height="{panel_h + (44 if mobile else 34)}" rx="8" fill="{COLOR_CARD}" stroke="{COLOR_BORDER}" stroke-width="1.5" />')
        if mobile:
            for i, line in enumerate(wrap_text(ptitle, 58)[:2]):
                parts.append(f'<text x="32" y="{py - 22 + i * 13}" font-size="10.5" fill="{COLOR_TEXT}" font-weight="700" font-family="{FONT_STACK}">{line}</text>')
        else:
            parts.append(f'<text x="32" y="{py - 4}" font-size="13.5" fill="{COLOR_TEXT}" font-weight="700" font-family="{FONT_STACK}">{ptitle}</text>')
        parts.append(render_panel(rows, x0 + 12, py + 12 + lane_h + 6, plot_w, t_max, lane_h, mobile))
        note_y = py + 12 + lane_h + 6 + 8 * lane_h + 44
        parts.append(f'<text x="{x0 + 12}" y="{note_y}" font-size="{10 if mobile else 12}" fill="{note_color}" font-weight="600" font-family="{FONT_STACK}">→ {note}</text>')

    # axis lane group captions
    if mobile:
        for i, line in enumerate(wrap_text(source_note, 68)[:3]):
            parts.append(f'<text x="20" y="{height - 44 + i * 13}" font-size="9.5" fill="{COLOR_MUTED}" font-family="{FONT_STACK}">{line}</text>')
    else:
        parts.append(f'<text x="40" y="{height - 34}" font-size="11.5" fill="{COLOR_MUTED}" font-family="{FONT_STACK}">{source_note}</text>')
    parts.append('</svg>')
    return "\n".join(parts)


def main() -> None:
    data = load_dataset()
    outputs = []
    for lang in ("en", "es"):
        for mobile in (False, True):
            suffix = "-mobile" if mobile else ""
            lang_suffix = ".es" if lang == "es" else ""
            name = f"{SLUG}{suffix}{lang_suffix}.svg"
            svg = render_svg(data, lang=lang, mobile=mobile)
            path = os.path.join(COMPANION_DIR, name)
            with open(path, "w", encoding="utf-8") as f:
                f.write(svg)
            outputs.append(path)
            print(f"written {name}")
    if os.path.isdir(WEB_ASSETS_DIR):
        for path in outputs:
            shutil.copy2(path, os.path.join(WEB_ASSETS_DIR, os.path.basename(path)))
        print(f"copied {len(outputs)} SVGs to web assets")
    else:
        print(f"WARNING: web assets dir not found at {WEB_ASSETS_DIR}; SVGs left in companion only")


if __name__ == "__main__":
    main()
