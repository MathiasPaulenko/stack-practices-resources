import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
ASSETS = RESULTS / "assets"
ASSETS.mkdir(parents=True, exist_ok=True)

INK = "#172033"
MUTED = "#667085"
GRID = "#d8dee8"
PANEL = "#ffffff"
GREEN = "#dff4e5"
GREEN_INK = "#17623a"
AMBER = "#fff0c7"
AMBER_INK = "#7a4d00"
RED = "#ffe1df"
RED_INK = "#93251f"
GRAY = "#eef1f5"
GRAY_INK = "#5f6875"
BLUE = "#dfeaff"
BLUE_INK = "#1d4f91"


def load(name):
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


def write_svg(name, width, height, body, title):
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">
<title id="title">{escape(title)}</title>
<desc id="desc">Generated from the companion laboratory JSON datasets.</desc>
<rect width="100%" height="100%" fill="{PANEL}"/>
{body}
</svg>
'''
    (ASSETS / name).write_text(svg, encoding="utf-8", newline="\n")


def text(x, y, value, size=13, fill=INK, weight=400, anchor="start"):
    return f'<text x="{x}" y="{y}" font-family="Inter,Segoe UI,Arial,sans-serif" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}">{escape(str(value))}</text>'


def cell_palette(status):
    status = str(status).lower()
    if "/" in status and status.endswith("delivered"):
        try:
            got, total = (int(part) for part in status.split()[0].split("/", 1))
            if got == total:
                return GREEN, GREEN_INK
            if got == 0:
                return RED, RED_INK
            return AMBER, AMBER_INK
        except ValueError:
            pass
    if status in {"restored", "replayed", "delivered"}:
        return GREEN, GREEN_INK
    if status == "lost":
        return RED, RED_INK
    if status == "n/a":
        return GRAY, GRAY_INK
    return AMBER, AMBER_INK


def concise_cell_lines(row_key, cell):
    status = str(cell.get("status", "n/a"))
    if status == "n/a":
        return ["single node"]
    if row_key == "crossInstanceFanout":
        return ["publish on A reached B"] if cell.get("delivered") else ["no cross-node copy"]
    if row_key == "crossNodeRecovery":
        return [f"recovered={str(cell.get('recovered')).lower()} · replay={str(cell.get('replayedMissed')).lower()}", f"room={str(cell.get('roomDeliveryAfterReconnect')).lower()}"]
    if row_key == "reconnectState":
        return [f"recovered={str(cell.get('recovered')).lower()}", f"same id={str(cell.get('sameSocketId')).lower()} · room={str(cell.get('roomDeliveryAfterReconnect')).lower()}"]
    if row_key == "missedRoomEvent":
        return ["offline packet replayed"] if cell.get("replayed") else ["offline packet missing"]
    if row_key == "manualDisconnect":
        return ["intentional close", "starts a new session"]
    if row_key == "expiredRecovery":
        return ["after maxDisconnectionDuration", "session is discarded"]
    if row_key == "noPriorOffset":
        return ["no pre-disconnect event", "no offset to resume"]
    if row_key == "redisOutage":
        return ["emitted while Redis down", "after broker restart"]
    if row_key == "serverRestart":
        missed = cell.get("replayedMissed")
        missed_text = "n/a" if missed is None else str(missed).lower()
        down = cell.get("restartDownMs")
        down_text = f"down={down}ms" if isinstance(down, int) else "down=n/a"
        return [f"rec={str(cell.get('recovered')).lower()} {down_text}", f"replay={missed_text} room={str(cell.get('roomDeliveryAfterRestart')).lower()}"]
    return [str(cell.get("detail", ""))[:32]]


def render_matrix(data):
    rows = data["rows"]
    cols = list(data["columns"].keys())
    labels = data["columns"]
    first_w = 218
    col_w = 190
    header_h = 78
    row_h = 78
    width = first_w + col_w * len(cols) + 34
    height = header_h + row_h * len(rows) + 42
    body = []
    body.append(text(18, 30, "Socket.io behavior matrix", 18, weight=700))
    x = first_w
    for col in cols:
        lines = labels[col].split(" / ")
        for i, line in enumerate(lines):
            body.append(text(x + 10, 48 + i * 16, line, 12, MUTED, 650))
        x += col_w

    for r, row in enumerate(rows):
        y = header_h + r * row_h
        body.append(f'<line x1="18" y1="{y}" x2="{width-16}" y2="{y}" stroke="{GRID}"/>')
        scenario_text = {"noPriorOffset": "No prior server event"}.get(row["key"], row["scenario"])
        words = scenario_text.split()
        scenario_lines = []
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            if len(candidate) <= 24:
                current = candidate
            else:
                scenario_lines.append(current)
                current = word
        if current:
            scenario_lines.append(current)
        for i, line in enumerate(scenario_lines[:2]):
            body.append(text(22, y + 29 + i * 15, line, 12.5, INK, 650))
        for c, col in enumerate(cols):
            cell = row["cells"][col]
            status = cell.get("status", "n/a")
            fill, ink = cell_palette(status)
            cx = first_w + c * col_w
            body.append(f'<rect x="{cx+6}" y="{y+8}" rx="8" width="{col_w-14}" height="{row_h-16}" fill="{fill}" stroke="{GRID}"/>')
            body.append(text(cx + 16, y + 32, status, 12, ink, 700))
            for i, line in enumerate(concise_cell_lines(row["key"], cell)[:2]):
                body.append(text(cx + 16, y + 50 + i * 13, line, 10.5, ink))
    write_svg("behavior-matrix.svg", width, height, "\n".join(body), "Socket.io behavior matrix")


def render_join_race(data):
    entries = []
    for run in data["runs"]:
        for variant in run["variants"]:
            entries.append({
                "adapter": run["adapter"],
                "variant": variant["variant"],
                "lossRate": variant["lossRate"],
                "received": variant["receivedCount"],
                "trials": variant["trials"],
            })
    width = 920
    left = 210
    chart_w = 500
    row_h = 54
    top = 66
    height = top + row_h * len(entries) + 54
    body = [text(18, 30, "Remote join-then-emit race: packet loss", 18, weight=700)]
    body.append(text(left, 52, "0%", 11, MUTED))
    body.append(text(left + chart_w, 52, "100%", 11, MUTED, anchor="end"))
    for i, item in enumerate(entries):
        y = top + i * row_h
        label = f"{item['adapter']} · {item['variant']}"
        pct = item["lossRate"] * 100
        bar_w = max(2, chart_w * item["lossRate"]) if pct else 0
        body.append(text(22, y + 27, label, 13, INK, 650))
        body.append(f'<rect x="{left}" y="{y+9}" width="{chart_w}" height="24" rx="7" fill="{GRAY}"/>')
        if bar_w:
            body.append(f'<rect x="{left}" y="{y+9}" width="{bar_w}" height="24" rx="7" fill="#c7433c"/>')
        body.append(text(left + chart_w + 18, y + 27, f"{pct:.0f}% loss · {item['received']}/{item['trials']} received", 12, RED_INK if pct else GREEN_INK, 650))
    body.append(text(22, height - 18, "Each trial joins a client on node B remotely from node A, then emits immediately.", 11, MUTED))
    write_svg("join-race.svg", width, height, "\n".join(body), "Socket.io remote join race results")


def render_load_balancer(data):
    entries = data["scenarios"]
    width = 920
    left = 250
    chart_w = 500
    row_h = 58
    top = 70
    height = top + row_h * len(entries) + 48
    body = [text(18, 30, "Load balancer transport behavior", 18, weight=700)]
    body.append(text(left, 52, "0% success", 11, MUTED))
    body.append(text(left + chart_w, 52, "100% success", 11, MUTED, anchor="end"))
    for i, item in enumerate(entries):
        y = top + i * row_h
        pct = item["successRate"] * 100
        bar_w = max(2, chart_w * item["successRate"]) if pct else 0
        color = "#2d8a55" if pct == 100 else ("#c7433c" if pct == 0 else "#c98b1f")
        body.append(text(22, y + 28, item["name"], 13, INK, 650))
        body.append(f'<rect x="{left}" y="{y+10}" width="{chart_w}" height="24" rx="7" fill="{GRAY}"/>')
        if bar_w:
            body.append(f'<rect x="{left}" y="{y+10}" width="{bar_w}" height="24" rx="7" fill="{color}"/>')
        body.append(text(left + chart_w + 18, y + 28, f"{pct:.0f}% · {item['successCount']}/{item['trials']} stable joins", 12, GREEN_INK if pct == 100 else RED_INK, 650))
    body.append(text(22, height - 18, "A stable join means the polling ack succeeded and the connection was still open after 650 ms.", 11, MUTED))
    write_svg("load-balancer.svg", width, height, "\n".join(body), "Socket.io load balancer transport results")


def render_timeline(data):
    events = data["events"]
    width = 980
    chart_left = 430
    chart_right = 855
    top = 72
    row_h = 26
    height = top + row_h * len(events) + 42
    max_ms = max(event["elapsedMs"] for event in events) or 1
    scale = (chart_right - chart_left) / max_ms
    body = [text(18, 30, "Redis Streams reconnect timeline", 18, weight=700)]
    body.append(text(chart_left, 52, "0 ms", 11, MUTED, anchor="middle"))
    body.append(text(chart_right, 52, f"{max_ms} ms", 11, MUTED, anchor="middle"))
    body.append(f'<line x1="{chart_left}" y1="58" x2="{chart_right}" y2="58" stroke="{GRID}"/>')
    for i, event in enumerate(events):
        y = top + i * row_h
        x = chart_left + event["elapsedMs"] * scale
        label = event["event"]
        if len(label) > 48:
            label = label[:45] + "…"
        body.append(f'<line x1="{chart_left}" y1="{y}" x2="{chart_right}" y2="{y}" stroke="{GRID}" stroke-width="0.7"/>')
        body.append(text(22, y + 4, label, 12, INK, 600))
        body.append(f'<circle cx="{x}" cy="{y}" r="5" fill="{BLUE_INK}"/>')
        body.append(text(chart_right + 16, y + 4, f"+{event['elapsedMs']} ms", 11, MUTED))
    write_svg("reconnect-timeline.svg", width, height, "\n".join(body), "Socket.io Redis Streams reconnect timeline")


def render_matrix_mobile(data):
    rows = data["rows"]
    cols = list(data["columns"].keys())
    labels = data["columns"]
    width = 430
    y = 58
    body = [text(18, 30, "Socket.io behavior matrix", 18, weight=700)]
    for col in cols:
        label = labels[col].replace(" / ", " · ")
        body.append(text(18, y, label, 13, MUTED, 700))
        y += 12
        for row in rows:
            cell = row["cells"][col]
            status = cell.get("status", "n/a")
            fill, ink = cell_palette(status)
            y += 28
            body.append(f'<rect x="14" y="{y-17}" rx="7" width="402" height="24" fill="{fill}" stroke="{GRID}"/>')
            scenario = {"noPriorOffset": "No prior server event"}.get(row["key"], row["scenario"])
            if len(scenario) > 33:
                scenario = scenario[:30] + "…"
            body.append(text(24, y, scenario, 10.5, ink, 650))
            body.append(text(404, y, status, 10.5, ink, 700, anchor="end"))
        y += 28
    write_svg("behavior-matrix-mobile.svg", width, y + 12, "\n".join(body), "Socket.io behavior matrix, mobile layout")


def render_bar_mobile(name, title, entries, value_key, label_key, note, higher_is_better=True):
    width = 430
    row_h = 62
    top = 62
    chart_w = 290
    height = top + row_h * len(entries) + 44
    body = [text(18, 30, title, 17, weight=700)]
    for i, item in enumerate(entries):
        y = top + i * row_h
        ratio = item[value_key]
        pct = ratio * 100
        bar_w = max(2, chart_w * ratio) if pct else 0
        if higher_is_better:
            color = "#2d8a55" if pct == 100 else ("#c7433c" if pct == 0 else "#c98b1f")
        else:
            color = "#2d8a55" if pct == 0 else ("#c98b1f" if pct < 20 else "#c7433c")
        label = item[label_key]
        if len(label) > 43:
            label = label[:40] + "…"
        body.append(text(18, y, label, 11.5, INK, 650))
        body.append(f'<rect x="18" y="{y+11}" width="{chart_w}" height="20" rx="6" fill="{GRAY}"/>')
        if bar_w:
            body.append(f'<rect x="18" y="{y+11}" width="{bar_w}" height="20" rx="6" fill="{color}"/>')
        good = pct == 100 if higher_is_better else pct == 0
        body.append(text(322, y + 26, f"{pct:.0f}%", 11, GREEN_INK if good else RED_INK, 700))
    body.append(text(18, height - 16, note, 10.5, MUTED))
    write_svg(name, width, height, "\n".join(body), title)


def render_join_race_mobile(data):
    entries = []
    for run in data["runs"]:
        for variant in run["variants"]:
            entries.append({
                "label": f"{run['adapter']} · {variant['variant']} · {variant['receivedCount']}/{variant['trials']} received",
                "lossRate": variant["lossRate"],
            })
    render_bar_mobile("join-race-mobile.svg", "Join-then-emit packet loss", entries, "lossRate", "label", "20 trials per variant; lower is safer.", higher_is_better=False)


def render_load_balancer_mobile(data):
    entries = []
    for item in data["scenarios"]:
        entries.append({
            "label": f"{item['name']} · {item['successCount']}/{item['trials']} stable",
            "successRate": item["successRate"],
        })
    render_bar_mobile("load-balancer-mobile.svg", "Load balancer transport behavior", entries, "successRate", "label", "Higher is better; polling round-robin fails before join.")


def render_timeline_mobile(data):
    events = data["events"]
    width = 430
    row_h = 43
    top = 58
    height = top + row_h * len(events) + 24
    body = [text(18, 30, "Redis Streams reconnect timeline", 17, weight=700)]
    for i, event in enumerate(events):
        y = top + i * row_h
        label = event["event"].replace(" through streams-b", " on streams-b")
        if len(label) > 43:
            label = label[:40] + "…"
        body.append(f'<circle cx="25" cy="{y+4}" r="5" fill="{BLUE_INK}"/>')
        if i < len(events) - 1:
            body.append(f'<line x1="25" y1="{y+10}" x2="25" y2="{y+row_h}" stroke="{GRID}"/>')
        body.append(text(42, y, f"+{event['elapsedMs']} ms", 10.5, MUTED, 700))
        body.append(text(42, y + 16, label, 11.5, INK, 600))
    write_svg("reconnect-timeline-mobile.svg", width, height, "\n".join(body), "Socket.io Redis Streams reconnect timeline, mobile layout")


def render_recovery_window(data):
    runs = data["runs"]
    durations = data["durationsMs"]
    width = 920
    left = 220
    col_w = 190
    top = 82
    row_h = 86
    height = top + row_h * len(runs) + 76
    cutoff_x = left + col_w * 2
    body = [text(18, 30, "Connection state recovery window", 18, weight=700)]
    body.append(text(18, 54, f"Configured maxDisconnectionDuration: {data['maxDisconnectionDurationMs']} ms", 11.5, MUTED))
    for i, duration in enumerate(durations):
        x = left + i * col_w
        body.append(text(x + col_w / 2, 70, f"offline {duration} ms", 12, MUTED, 700, anchor="middle"))
    body.append(f'<line x1="{cutoff_x}" y1="{top-12}" x2="{cutoff_x}" y2="{top + row_h * len(runs)}" stroke="{RED_INK}" stroke-width="1.5" stroke-dasharray="5 4"/>')
    body.append(text(cutoff_x + 7, top - 16, "expiry", 10.5, RED_INK, 700))
    for r, run in enumerate(runs):
        y = top + r * row_h
        label = run["label"].replace(" / recovery on", "")
        body.append(text(22, y + 34, label, 13, INK, 700))
        body.append(text(22, y + 52, run["reconnectNode"], 11, MUTED))
        for c, cell in enumerate(run["cells"]):
            x = left + c * col_w
            rate = cell["recoveryRate"]
            if rate == 1:
                fill, ink = GREEN, GREEN_INK
            elif rate == 0:
                fill, ink = RED, RED_INK
            else:
                fill, ink = AMBER, AMBER_INK
            body.append(f'<rect x="{x+8}" y="{y+8}" rx="8" width="{col_w-18}" height="{row_h-16}" fill="{fill}" stroke="{GRID}"/>')
            body.append(text(x + 20, y + 36, f"{cell['recoveredCount']}/{data['trialsPerCell']} recovered", 12.5, ink, 700))
            actual_values = [attempt["actualOfflineMs"] for attempt in cell["attempts"]]
            actual = f"{min(actual_values)}–{max(actual_values)}"
            body.append(text(x + 20, y + 55, f"replay {cell['replayedCount']}/{data['trialsPerCell']} · {actual} ms", 10.5, ink))
    body.append(text(22, height - 34, "Manual reconnects after controlled offline periods. Clustered adapters reconnect to the other node.", 11, MUTED))
    body.append(text(22, height - 16, "The probes prove window enforcement in this lab; they are not a latency benchmark.", 11, MUTED))
    write_svg("recovery-window.svg", width, height, "\n".join(body), "Socket.io connection recovery window measurements")


def render_recovery_window_mobile(data):
    width = 430
    top = 64
    adapter_h = 112
    height = top + adapter_h * len(data["runs"]) + 30
    body = [text(18, 30, "Connection recovery window", 17, weight=700)]
    body.append(text(18, 52, f"cutoff {data['maxDisconnectionDurationMs']} ms · {data['trialsPerCell']} trials per cell", 10.5, MUTED))
    for r, run in enumerate(data["runs"]):
        y = top + r * adapter_h
        label = run["label"].replace(" / recovery on", "")
        body.append(text(18, y, label, 12.5, INK, 700))
        cell_w = 126
        for c, cell in enumerate(run["cells"]):
            x = 18 + c * (cell_w + 8)
            rate = cell["recoveryRate"]
            if rate == 1:
                fill, ink = GREEN, GREEN_INK
            elif rate == 0:
                fill, ink = RED, RED_INK
            else:
                fill, ink = AMBER, AMBER_INK
            body.append(f'<rect x="{x}" y="{y+13}" rx="7" width="{cell_w}" height="66" fill="{fill}" stroke="{GRID}"/>')
            body.append(text(x + 9, y + 34, f"{cell['targetOfflineMs']} ms", 10.5, ink, 700))
            body.append(text(x + 9, y + 52, f"{cell['recoveredCount']}/{data['trialsPerCell']} recovered", 10.5, ink, 700))
            body.append(text(x + 9, y + 68, f"replay {cell['replayedCount']}/{data['trialsPerCell']}", 10, ink))
    write_svg("recovery-window-mobile.svg", width, height, "\n".join(body), "Socket.io recovery window measurements, mobile layout")


def lb_display_requests(scenario):
    limit = 3 if scenario["probeKind"] == "round-robin" else 4
    return scenario["requests"][:limit]


def lb_row(x, y, width, entry):
    ok = entry["status"] == 200
    fill = GREEN if ok else RED
    ink = GREEN_INK if ok else RED_INK
    sid = "sid" if entry["hasSessionId"] else "handshake"
    body = []
    body.append(f'<rect x="{x}" y="{y}" rx="7" width="{width}" height="39" fill="{fill}" stroke="{GRID}"/>')
    body.append(text(x + 10, y + 24, f"{entry['sequence']}", 10.5, ink, 700))
    body.append(text(x + 34, y + 24, f"{entry['method']} · {sid}", 11, ink, 700))
    body.append(text(x + width - 142, y + 24, f"HTTP {entry['status']}", 10.5, ink, 700))
    body.append(text(x + width - 12, y + 24, entry["upstreamNode"], 10.5, ink, 700, anchor="end"))
    return "\n".join(body)


def render_lb_sequence(data):
    width = 980
    panel_w = 452
    top = 78
    panel_h = 246
    height = top + panel_h + 64
    body = [text(18, 30, "Why polling breaks behind round-robin", 18, weight=700)]
    body.append(text(18, 54, "Normalized NGINX upstream log sequence from real Socket.io polling probes", 11.5, MUTED))
    for p, scenario in enumerate(data["scenarios"]):
        x = 18 + p * (panel_w + 28)
        body.append(f'<rect x="{x}" y="{top}" rx="10" width="{panel_w}" height="{panel_h}" fill="#fbfcfe" stroke="{GRID}"/>')
        ok = scenario["probeKind"] == "sticky"
        ink = GREEN_INK if ok else RED_INK
        outcome = "stable join" if ok else "join failed"
        body.append(text(x + 14, top + 26, scenario["name"], 12.5, INK, 700))
        body.append(text(x + panel_w - 14, top + 26, outcome, 11, ink, 700, anchor="end"))
        for i, entry in enumerate(lb_display_requests(scenario)):
            body.append(lb_row(x + 12, top + 43 + i * 47, panel_w - 24, entry))
        note = "handshake on one node, write on the other" if not ok else "every request stays on one upstream"
        body.append(text(x + 14, top + panel_h - 16, note, 10.5, ink, 700))
    body.append(text(22, height - 24, "The probe query is used only to correlate log lines; random Engine.IO tokens are normalized away.", 11, MUTED))
    write_svg("lb-sequence.svg", width, height, "\n".join(body), "Socket.io polling request sequence behind round-robin and sticky load balancers")


def render_lb_sequence_mobile(data):
    width = 430
    panel_h = 238
    top = 66
    height = top + panel_h * len(data["scenarios"]) + 52
    body = [text(18, 30, "Why polling breaks behind round-robin", 16.5, weight=700)]
    body.append(text(18, 52, "normalized NGINX upstream sequence", 10.5, MUTED))
    for p, scenario in enumerate(data["scenarios"]):
        y0 = top + p * (panel_h + 16)
        body.append(f'<rect x="14" y="{y0}" rx="9" width="402" height="{panel_h-16}" fill="#fbfcfe" stroke="{GRID}"/>')
        ok = scenario["probeKind"] == "sticky"
        ink = GREEN_INK if ok else RED_INK
        body.append(text(26, y0 + 24, scenario["name"], 11.5, INK, 700))
        for i, entry in enumerate(lb_display_requests(scenario)):
            y = y0 + 39 + i * 42
            ok_entry = entry["status"] == 200
            fill = GREEN if ok_entry else RED
            entry_ink = GREEN_INK if ok_entry else RED_INK
            sid = "sid" if entry["hasSessionId"] else "handshake"
            body.append(f'<rect x="24" y="{y}" rx="6" width="382" height="34" fill="{fill}" stroke="{GRID}"/>')
            body.append(text(34, y + 21, f"{entry['sequence']} · {entry['method']} · {sid}", 10, entry_ink, 700))
            body.append(text(398, y + 21, f"{entry['status']} · {entry['upstreamNode']}", 10, entry_ink, 700, anchor="end"))
        note = "round-robin splits the session" if not ok else "sticky keeps one upstream"
        body.append(text(26, y0 + panel_h - 29, note, 10, ink, 700))
    write_svg("lb-sequence-mobile.svg", width, height, "\n".join(body), "Socket.io polling upstream sequence, mobile layout")


def main():
    matrix = load("behavior-matrix.json")
    join_race = load("join-race.json")
    load_balancer = load("load-balancer.json")
    lb_sequence = load("lb-sequence.json")
    recovery_window = load("recovery-window.json")
    timeline = load("reconnect-timeline.json")
    render_matrix(matrix)
    render_matrix_mobile(matrix)
    render_join_race(join_race)
    render_join_race_mobile(join_race)
    render_load_balancer(load_balancer)
    render_load_balancer_mobile(load_balancer)
    render_lb_sequence(lb_sequence)
    render_lb_sequence_mobile(lb_sequence)
    render_recovery_window(recovery_window)
    render_recovery_window_mobile(recovery_window)
    render_timeline(timeline)
    render_timeline_mobile(timeline)
    print(f"rendered SVG assets in {ASSETS}")


if __name__ == "__main__":
    main()
