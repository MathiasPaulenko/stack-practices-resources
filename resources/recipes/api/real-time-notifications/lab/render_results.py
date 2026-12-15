#!/usr/bin/env python3
"""Render SVG evidence charts for the notification delivery lab."""

import html
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
INK = "#101828"
MUTED = "#667085"
GRID = "#d0d5dd"
PASS = "#16803c"
FAIL = "#b42318"
BLUE = "#155eef"
AMBER = "#b54708"

SCENARIOS = [
    ("cross-instance-room", "room fan-out"),
    ("user-targeting", "user target"),
    ("ephemeral-offline-loss", "offline loss"),
    ("replay-same-instance", "same replay"),
    ("replay-sibling-instance", "sibling replay"),
    ("dedupe-overlap", "dedupe"),
    ("expired-cursor-gap", "expired gap"),
    ("unauthorized-user-close", "auth close"),
    ("instance-failover-replay", "failover"),
]

BACKEND_LABELS = {"node": "Node.js", "python": "Python", "java": "Java"}

DESKTOP_SCENARIO_LINES = {
    "cross-instance-room": ("room", "fan-out"),
    "user-targeting": ("user", "target"),
    "ephemeral-offline-loss": ("offline", "loss"),
    "replay-same-instance": ("same", "replay"),
    "replay-sibling-instance": ("sibling", "replay"),
    "dedupe-overlap": ("client", "dedupe"),
    "expired-cursor-gap": ("expired", "gap"),
    "unauthorized-user-close": ("auth", "close"),
    "instance-failover-replay": ("instance", "failover"),
}


def esc(value):
    return html.escape(str(value), quote=True)


def write(path: Path, content: str) -> None:
    path.write_text(content + "\n", encoding="utf-8")
    print("wrote", path)


def text(x, y, value, size=12, color=MUTED, weight=400, anchor="start"):
    return (
        f'<text x="{x}" y="{y}" font-family="Arial, sans-serif" font-size="{size}" '
        f'font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{esc(value)}</text>'
    )


def short_event(value: str) -> str:
    if value.startswith("client connected"):
        return value.replace("client connected to ", "connected to ")
    if value.startswith("seed "):
        return "seed received"
    if value == "client disconnected":
        return "disconnected"
    if value.startswith("missed message") and "published" in value:
        return "missed publish"
    if value.startswith("missed message") and "replayed" in value:
        return "replayed by sibling"
    return value


def render_matrix(data: dict) -> None:
    width, height = 980, 480
    left, top = 118, 142
    cell_w, cell_h = 92, 62
    measured = data["generatedAt"][:10]
    rows = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(24, 34, "One notification contract, three runtimes", 22, INK, 700),
        text(24, 58, f"Measured {measured} by lab/run.js against two live instances per backend", 13),
    ]
    for index, (scenario_id, _) in enumerate(SCENARIOS):
        x = left + index * cell_w + (cell_w - 9) / 2
        first, second = DESKTOP_SCENARIO_LINES[scenario_id]
        rows.append(text(x, 104, first, 13, INK, 700, "middle"))
        rows.append(text(x, 121, second, 13, INK, 700, "middle"))

    backend_items = [(name, data["backends"][name]) for name in ("node", "python", "java") if name in data["backends"]]
    for row_index, (name, backend) in enumerate(backend_items):
        y = top + row_index * 82
        rows.append(text(24, y + 27, BACKEND_LABELS.get(name, name), 15, INK, 700))
        rows.append(text(24, y + 47, "2 instances", 13))
        results = {item["id"]: item for item in backend["scenarios"]}
        for col_index, (scenario_id, _) in enumerate(SCENARIOS):
            result = results.get(scenario_id, {"passed": False, "detail": "missing"})
            x = left + col_index * cell_w
            color = PASS if result["passed"] else FAIL
            rows.append(f'<rect x="{x}" y="{y}" width="{cell_w - 9}" height="{cell_h}" rx="6" fill="{color}" opacity="0.12"/>')
            rows.append(f'<rect x="{x}" y="{y}" width="{cell_w - 9}" height="{cell_h}" rx="6" fill="none" stroke="{color}" stroke-width="1.5"/>')
            rows.append(text(x + (cell_w - 9) / 2, y + 38, "PASS" if result["passed"] else "FAIL", 14, color, 700, "middle"))
    rows.append(text(24, 418, "Every cell is a black-box WebSocket/HTTP scenario, not a source-code comparison.", 13))
    rows.append(text(24, 441, "Redis Streams retained 20 messages per target.", 13))
    rows.append(text(24, 464, f"Dataset: results/delivery-matrix.json · run {data['runId']} · {data['totals']['passed']}/{data['totals']['total']} checks passed", 13))
    rows.append("</svg>")
    write(RESULTS / "notification-delivery-matrix.svg", "\n".join(rows))

    width, height = 375, 880
    rows = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(18, 30, "Notification delivery matrix", 18, INK, 700),
        text(18, 52, f"Measured {measured}; two instances per backend", 13),
    ]
    y = 78
    for name, backend in backend_items:
        rows.append(text(18, y, BACKEND_LABELS.get(name, name), 16, INK, 700))
        y += 30
        results = {item["id"]: item for item in backend["scenarios"]}
        for scenario_id, label in SCENARIOS:
            result = results.get(scenario_id, {"passed": False})
            color = PASS if result["passed"] else FAIL
            rows.append(f'<circle cx="29" cy="{y - 4}" r="5" fill="{color}"/>')
            rows.append(text(48, y, label, 13, INK, 700))
            rows.append(text(350, y, "PASS" if result["passed"] else "FAIL", 13, color, 700, "end"))
            y += 24
        y += 16
    rows.append(text(18, y + 4, f"{data['totals']['passed']}/{data['totals']['total']} checks passed · run {data['runId']}", 13, INK, 700))
    rows.append("</svg>")
    write(RESULTS / "notification-delivery-matrix-mobile.svg", "\n".join(rows))


def render_timeline(data: dict) -> None:
    events = data["events"]
    end = max(event["elapsedMs"] for event in events) + 30
    width, height = 900, 400
    left, right, y = 70, 850, 184
    scale = (right - left) / max(end, 1)
    measured = data["generatedAt"][:10]

    def x_at(ms):
        return left + ms * scale

    rows = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(24, 34, "A cursor survives the move to another instance", 22, INK, 700),
        text(24, 58, f"Measured {measured}; scenario {data['scenario']} on the {BACKEND_LABELS.get(data['backend'], data['backend'])} backend", 12),
        f'<line x1="{left}" y1="{y}" x2="{right}" y2="{y}" stroke="{GRID}" stroke-width="2"/>',
    ]
    tick_step = next(step for step in (5, 10, 15, 20, 25, 50, 100, 250, 500, 1000) if end / step <= 7)
    for ms in range(0, end + 1, tick_step):
        x = x_at(ms)
        rows.append(f'<line x1="{x}" y1="{y - 5}" x2="{x}" y2="{y + 5}" stroke="{GRID}" stroke-width="1"/>')
        rows.append(text(x, y + 48, f"{ms} ms", 12, MUTED, 400, "middle"))
    for index, event in enumerate(events):
        x = x_at(event["elapsedMs"])
        color = BLUE if index < 2 else AMBER if index < 4 else PASS
        above = index % 2 == 0
        rows.append(f'<circle cx="{x}" cy="{y}" r="6" fill="{color}"/>')
        label_y = y - 26 - (index % 2) * 22 if above else y + 76 + ((index // 2) % 2) * 24
        rows.append(f'<line x1="{x}" y1="{y}" x2="{x}" y2="{label_y - 8 if above else label_y - 14}" stroke="{color}" stroke-width="1"/>')
        rows.append(text(x, label_y, short_event(event["event"]), 12, color, 700, "middle"))
    rows.append(text(70, 356, "The second instance did not need a consumer-group checkpoint or a sticky session:", 13, INK, 700))
    rows.append(text(70, 378, "the client supplied lastSeen and XRANGE returned only entries after it.", 13, INK, 700))
    rows.append("</svg>")
    write(RESULTS / "notification-reconnect-timeline.svg", "\n".join(rows))

    width, height = 375, 610
    x, top, bottom = 112, 105, 500
    scale = (bottom - top) / max(end, 1)
    rows = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(18, 30, "Cursor reconnect timeline", 18, INK, 700),
        text(18, 52, f"Measured {measured}", 13),
        f'<line x1="{x}" y1="{top}" x2="{x}" y2="{bottom}" stroke="{GRID}" stroke-width="2"/>',
    ]
    previous_label_y = top - 32
    for index, event in enumerate(events):
        yy = top + event["elapsedMs"] * scale
        label_y = max(yy, previous_label_y + 32)
        previous_label_y = label_y
        color = BLUE if index < 2 else AMBER if index < 4 else PASS
        rows.append(f'<circle cx="{x}" cy="{yy}" r="6" fill="{color}"/>')
        rows.append(f'<line x1="{x + 6}" y1="{yy}" x2="137" y2="{label_y}" stroke="{color}" stroke-width="1"/>')
        rows.append(text(145, label_y + 4, short_event(event["event"]), 13, color, 700))
        rows.append(text(356, label_y + 4, f"+{event['elapsedMs']} ms", 13, MUTED, 400, "end"))
    rows.append(text(18, 545, "lastSeen made the cursor portable across instances.", 13, INK, 700))
    rows.append("</svg>")
    write(RESULTS / "notification-reconnect-timeline-mobile.svg", "\n".join(rows))


def render_scaling(data: dict) -> None:
    samples = data["samples"]
    measured = data["generatedAt"][:10]
    by_entries = {sample["entriesPerKey"]: sample for sample in samples}
    growth_ratio = by_entries[100]["memoryUsageBytes"]["averagePerStream"] / by_entries[20]["memoryUsageBytes"]["averagePerStream"]
    width, height = 760, 450
    baseline, top = 340, 105
    max_mib = 150
    scale = (baseline - top) / max_mib
    bar_w = 64
    gap = 104
    left = 104

    rows = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(24, 34, "Redis Stream memory grows in allocation steps", 22, INK, 700),
        text(24, 58, f"Measured {measured} on Redis 7.4 Alpine; 100 independent streams per point", 13),
    ]
    for value in (0, 50, 100, 150):
        y = baseline - value * scale
        rows.append(f'<line x1="72" y1="{y}" x2="720" y2="{y}" stroke="{GRID}" stroke-width="1"/>')
        rows.append(text(62, y + 4, str(value), 12, MUTED, 400, "end"))
    rows.append(text(720, 92, "MiB at 10,000 targets", 12, MUTED, 700, "end"))

    for index, sample in enumerate(samples):
        mib = sample["projectionFor10000Targets"]["usingMemoryUsageMiB"]
        entries = sample["entriesPerKey"]
        x = left + index * gap
        bar_h = mib * scale
        y = baseline - bar_h
        color = BLUE if entries <= 20 else AMBER
        rows.append(f'<rect x="{x}" y="{y}" width="{bar_w}" height="{bar_h}" rx="5" fill="{color}" opacity="0.82"/>')
        rows.append(text(x + bar_w / 2, y - 10, f"{mib:.1f}", 13, INK, 700, "middle"))
        rows.append(text(x + bar_w / 2, baseline + 23, str(entries), 13, INK, 700, "middle"))
        rows.append(text(x + bar_w / 2, baseline + 42, "entries", 11, MUTED, 400, "middle"))

    plateau_y = top - 18
    rows.append(f'<path d="M {left} {plateau_y} H {left + 3 * gap + bar_w}" stroke="{BLUE}" stroke-width="2"/>')
    rows.append(text(left + 1.5 * gap + bar_w / 2, plateau_y - 10, "same object size from 1 through 20 retained entries", 13, BLUE, 700, "middle"))
    rows.append(text(104, 416, f"The naive linear estimate is wrong here: 100 entries cost about {growth_ratio:.1f}× the 20-entry object, not 5×.", 13, INK, 700))
    rows.append(text(104, 438, f"Dataset: results/retention-scaling.json · payload 39 chars, 5 fields · exact MAXLEN per point", 12))
    rows.append("</svg>")
    write(RESULTS / "notification-retention-scaling.svg", "\n".join(rows))

    width, height = 375, 500
    rows = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        text(18, 30, "Stream memory scaling", 18, INK, 700),
        text(18, 52, f"Redis 7.4 · measured {measured}", 13),
        text(18, 78, "MiB projected at 10,000 targets", 13, MUTED, 700),
    ]
    y = 112
    max_bar_w = 196
    for sample in samples:
        mib = sample["projectionFor10000Targets"]["usingMemoryUsageMiB"]
        entries = sample["entriesPerKey"]
        bar_w_px = max(4, mib / max_mib * max_bar_w)
        color = BLUE if entries <= 20 else AMBER
        label = f"{entries} entries" if entries != 1 else "1 entry"
        rows.append(text(18, y + 13, label, 13, INK, 700))
        rows.append(f'<rect x="104" y="{y}" width="{bar_w_px}" height="18" rx="4" fill="{color}" opacity="0.84"/>')
        rows.append(text(352, y + 14, f"{mib:.1f}", 13, INK, 700, "end"))
        y += 42
    rows.append(text(18, y + 18, "1–20 entries share one object size.", 13, BLUE, 700))
    rows.append(text(18, y + 40, f"100 entries cost about {growth_ratio:.1f}×, not 5×.", 13, INK, 700))
    rows.append(text(18, y + 68, "Dataset: results/retention-scaling.json", 12))
    rows.append("</svg>")
    write(RESULTS / "notification-retention-scaling-mobile.svg", "\n".join(rows))


def main() -> None:
    matrix = json.loads((RESULTS / "delivery-matrix.json").read_text(encoding="utf-8"))
    render_matrix(matrix)
    timeline_path = RESULTS / "reconnect-timeline.json"
    if timeline_path.exists():
        render_timeline(json.loads(timeline_path.read_text(encoding="utf-8")))
    scaling_path = RESULTS / "retention-scaling.json"
    if scaling_path.exists():
        render_scaling(json.loads(scaling_path.read_text(encoding="utf-8")))


if __name__ == "__main__":
    main()
