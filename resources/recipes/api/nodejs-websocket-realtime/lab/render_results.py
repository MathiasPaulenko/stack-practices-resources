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
        return [f"recovered={str(cell.get('recovered')).lower()} · replay={missed_text}", f"room={str(cell.get('roomDeliveryAfterRestart')).lower()}"]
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


def main():
    matrix = load("behavior-matrix.json")
    join_race = load("join-race.json")
    load_balancer = load("load-balancer.json")
    timeline = load("reconnect-timeline.json")
    render_matrix(matrix)
    render_matrix_mobile(matrix)
    render_join_race(join_race)
    render_join_race_mobile(join_race)
    render_load_balancer(load_balancer)
    render_load_balancer_mobile(load_balancer)
    render_timeline(timeline)
    render_timeline_mobile(timeline)
    print(f"rendered SVG assets in {ASSETS}")


if __name__ == "__main__":
    main()
