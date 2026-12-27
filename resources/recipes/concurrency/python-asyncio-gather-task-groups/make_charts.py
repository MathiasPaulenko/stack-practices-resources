"""Generate the failure/cancellation timeline SVGs from measured events.

Reads outputs/failure-cancellation.jsonl (produced by fanout_lab.py) and
renders EN/ES, desktop/mobile variants. The measurement date comes from the
matrix file methodology, never from a literal in this script.
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

OUTPUT_DIR = Path(__file__).parent / "outputs"
CHART_DIR = OUTPUT_DIR / "charts"

COLORS = {
    "ink": "#172033",
    "muted": "#5f6b7a",
    "grid": "#dbe2ea",
    "blue": "#2563eb",
    "cyan": "#0891b2",
    "orange": "#ea580c",
    "red": "#dc2626",
    "green": "#059669",
    "purple": "#7c3aed",
    "gray": "#94a3b8",
    "panel": "#f8fafc",
    "caller": "#0f766e",
}

TEXT = {
    "en": {
        "title": "One failure, two very different fan-out aftermaths",
        "subtitle": "Instrumented asyncio.sleep workers, one measured run on Python {python}. Same clock in both panels.",
        "gather_panel": "gather (default): the caller leaves, the siblings don't",
        "tg_panel": "TaskGroup: siblings are cancelled, the group waits for cleanup",
        "caller_raised": "caller gets ValueError at {t:.0f} ms",
        "erased": "this PermissionError reaches nobody",
        "erased_note": "no caller, no loop handler, no warning — verified across Python 3.12–3.15",
        "keeps_running": "sibling still running after the caller left",
        "cancelled": "sibling cancelled {t:.1f} ms after the failure",
        "cleanup": "async cleanup",
        "group_exit": "the caller gets the ExceptionGroup at {t:.0f} ms, after cleanup — not at the failure",
        "ms": "ms",
        "source": "Source: fanout_lab.py scenarios gather-second-error and taskgroup-failure, measured {date}. Harness and JSONL events in this repository.",
        "legend_start": "running",
        "legend_fail": "failure",
        "legend_success": "success",
        "legend_cancel": "cancellation/cleanup",
    },
    "es": {
        "title": "Un fallo, dos aftermaths de fan-out muy distintos",
        "subtitle": "Workers instrumentados con asyncio.sleep, una corrida medida en Python {python}. El mismo reloj en ambos paneles.",
        "gather_panel": "gather (por defecto): el caller se va, los siblings no",
        "tg_panel": "TaskGroup: los siblings se cancelan y el grupo espera el cleanup",
        "caller_raised": "el caller recibe ValueError a los {t:.0f} ms",
        "erased": "este PermissionError no llega a nadie",
        "erased_note": "ni caller, ni handler del loop, ni warning — verificado en Python 3.12–3.15",
        "keeps_running": "el sibling sigue corriendo tras irse el caller",
        "cancelled": "sibling cancelado {t:.1f} ms tras el fallo",
        "cleanup": "cleanup asíncrono",
        "group_exit": "el caller recibe el ExceptionGroup a los {t:.0f} ms, tras el cleanup — no en el fallo",
        "ms": "ms",
        "source": "Fuente: escenarios gather-second-error y taskgroup-failure de fanout_lab.py, medido el {date}. Harness y eventos JSONL en este repositorio.",
        "legend_start": "ejecutando",
        "legend_fail": "fallo",
        "legend_success": "éxito",
        "legend_cancel": "cancelación/cleanup",
    },
}

TASK_LABELS = {
    "en": {
        "fast-fail": "fast-fail (raises ValueError)",
        "slow-fail": "slow-fail (raises PermissionError)",
        "slow-success": "slow-success",
        "caller": "caller",
        "fail-a": "fail-a (raises ValueError)",
        "fail-b": "fail-b (raises KeyError)",
        "innocent-slow": "innocent-slow (async cleanup)",
    },
    "es": {
        "fast-fail": "fast-fail (lanza ValueError)",
        "slow-fail": "slow-fail (lanza PermissionError)",
        "slow-success": "slow-success",
        "caller": "caller",
        "fail-a": "fail-a (lanza ValueError)",
        "fail-b": "fail-b (lanza KeyError)",
        "innocent-slow": "innocent-slow (cleanup asíncrono)",
    },
}


def load_events() -> list[dict]:
    lines = (OUTPUT_DIR / "failure-cancellation.jsonl").read_text(
        encoding="utf-8"
    ).splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def load_methodology() -> tuple[str, str]:
    matrix = json.loads((OUTPUT_DIR / "fanout-matrix.json").read_text(encoding="utf-8"))
    meth = matrix["methodology"]
    return meth.get("python", "3.x"), meth.get("measuredAt", "")


def text(x, y, value, size=13, color=COLORS["ink"], weight=400, anchor="start", style=""):
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{color}" '
        f'font-weight="{weight}" text-anchor="{anchor}" '
        f'font-family="ui-sans-serif, system-ui, sans-serif"{style}>{escape(value)}</text>'
    )


def scenario_events(events: list[dict], scenario: str) -> dict[str, list[dict]]:
    lanes: dict[str, list[dict]] = {}
    for event in events:
        if event["scenario"] != scenario:
            continue
        lanes.setdefault(event["task"], []).append(event)
    return lanes


def lane_span(lane_events: list[dict]) -> tuple[float, float]:
    start = min((e["t_ms"] for e in lane_events if e["event"] == "start"), default=0.0)
    end = max(e["t_ms"] for e in lane_events)
    return start, end


def render(lang: str, mobile: bool) -> str:
    t = TEXT[lang]
    labels = TASK_LABELS[lang]
    events = load_events()
    python, measured_at = load_methodology()

    width = 420 if mobile else 920
    left_label = 30 if mobile else 210
    right_pad = 24
    x0 = left_label + (110 if mobile else 0)
    x1 = width - right_pad
    t_max = 420.0

    def sx(ms: float) -> float:
        return x0 + (ms / t_max) * (x1 - x0)

    gather = scenario_events(events, "gather-second-error")
    taskgroup = scenario_events(events, "taskgroup-failure")

    parts: list[str] = []
    y = 26
    title_size = 15 if mobile else 19
    parts.append(text(16, y, t["title"], size=title_size, weight=700))
    y += 20
    subtitle = t["subtitle"].format(python=python)
    if mobile:
        # Wrap the subtitle roughly in half for narrow viewports.
        mid = len(subtitle) // 2
        split = subtitle.rfind(" ", 0, mid + 20)
        parts.append(text(16, y, subtitle[:split], size=11, color=COLORS["muted"]))
        y += 15
        parts.append(text(16, y, subtitle[split + 1:], size=11, color=COLORS["muted"]))
        y += 12
    else:
        parts.append(text(16, y, subtitle, size=12.5, color=COLORS["muted"]))
        y += 14

    lane_h = 34 if mobile else 38

    def draw_panel(panel_title: str, lanes: dict[str, list[dict]], order: list[str], y: float, annotations) -> float:
        y += 22
        parts.append(text(16, y, panel_title, size=12 if mobile else 14.5, weight=600))
        y += 10
        panel_top = y
        for task in order:
            lane = lanes.get(task, [])
            y += lane_h
            cy = y - lane_h / 2
            label = labels.get(task, task)
            if mobile:
                parts.append(text(16, y - lane_h + 13, label, size=10.5, color=COLORS["muted"]))
            else:
                parts.append(text(x0 - 10, cy + 4, label, size=12, color=COLORS["muted"], anchor="end"))
            start, end = lane_span(lane)
            if task == "caller":
                for event in lane:
                    color = COLORS["caller"]
                    parts.append(
                        f'<line x1="{sx(event["t_ms"]):.1f}" y1="{cy - 9:.1f}" x2="{sx(event["t_ms"]):.1f}" y2="{cy + 9:.1f}" stroke="{color}" stroke-width="2.5"/>'
                    )
                    parts.append(
                        f'<circle cx="{sx(event["t_ms"]):.1f}" cy="{cy:.1f}" r="4.5" fill="{color}"/>'
                    )
                continue
            # running span
            cancel_events = [e for e in lane if e["event"] in ("cancelled",)]
            fail_events = [e for e in lane if e["event"] == "fail"]
            success_events = [e for e in lane if e["event"] in ("success", "success-after-cancel")]
            cleanup_start = next((e for e in lane if e["event"] == "cleanup-start"), None)
            cleanup_end = next((e for e in lane if e["event"] == "cleanup-end"), None)
            run_end = end
            parts.append(
                f'<rect x="{sx(start):.1f}" y="{cy - 4:.1f}" width="{max(sx(run_end) - sx(start), 2):.1f}" height="8" fill="{COLORS["blue"]}" opacity="0.28" rx="3"/>'
            )
            if cleanup_start and cleanup_end:
                parts.append(
                    f'<rect x="{sx(cleanup_start["t_ms"]):.1f}" y="{cy - 4:.1f}" width="{max(sx(cleanup_end["t_ms"]) - sx(cleanup_start["t_ms"]), 2):.1f}" height="8" fill="{COLORS["purple"]}" opacity="0.75" rx="3"/>'
                )
            for event in fail_events:
                parts.append(
                    f'<circle cx="{sx(event["t_ms"]):.1f}" cy="{cy:.1f}" r="5.5" fill="{COLORS["red"]}"/>'
                )
                parts.append(
                    text(sx(event["t_ms"]) + (8 if not mobile else 6), cy - 8, event["detail"], size=10.5, color=COLORS["red"], weight=600)
                )
            for event in success_events:
                parts.append(
                    f'<circle cx="{sx(event["t_ms"]):.1f}" cy="{cy:.1f}" r="5.5" fill="{COLORS["green"]}"/>'
                )
            for event in cancel_events:
                parts.append(
                    f'<circle cx="{sx(event["t_ms"]):.1f}" cy="{cy:.1f}" r="5" fill="{COLORS["orange"]}"/>'
                )
        y = annotations(y, panel_top)
        return y

    def gather_annotations(y: float, panel_top: float) -> float:
        caller_ev = gather.get("caller", [{}])[0]
        slow_fail = [e for e in gather.get("slow-fail", []) if e["event"] == "fail"][0]
        cy_caller = panel_top + lane_h * 4 - lane_h / 2
        parts.append(
            text(sx(caller_ev.get("t_ms", 0)) - (110 if mobile else 0), cy_caller + 22, t["caller_raised"].format(t=caller_ev.get("t_ms", 0)), size=11, color=COLORS["caller"], weight=600)
        )
        y += 6
        fail_x = sx(slow_fail["t_ms"])
        if mobile:
            parts.append(text(16, y + 12, t["erased"], size=11, color=COLORS["red"], weight=600))
            y += 15
            parts.append(text(16, y + 12, t["erased_note"], size=10, color=COLORS["muted"]))
            y += 16
        else:
            parts.append(text(min(fail_x + 8, x1 - 330), y + 12, t["erased"], size=11.5, color=COLORS["red"], weight=600))
            parts.append(text(min(fail_x + 8, x1 - 330), y + 27, t["erased_note"], size=10.5, color=COLORS["muted"]))
            y += 22
        parts.append(
            f'<line x1="{fail_x:.1f}" y1="{panel_top + lane_h * 2 - 12:.1f}" x2="{fail_x:.1f}" y2="{y + 4:.1f}" stroke="{COLORS["red"]}" stroke-width="1" stroke-dasharray="3 3" opacity="0.55"/>'
        )
        return y + 8

    def taskgroup_annotations(y: float, panel_top: float) -> float:
        tg_caller = taskgroup.get("caller", [{}])[0]
        cancel_ev = next((e for e in taskgroup.get("innocent-slow", []) if e["event"] == "cancelled"), None)
        fail_ev = next((e for e in taskgroup.get("fail-a", []) if e["event"] == "fail"), None)
        exit_t = tg_caller.get("t_ms", 0)
        cy_caller = panel_top + lane_h * 4 - lane_h / 2
        y += 2
        if cancel_ev and fail_ev:
            delta = cancel_ev["t_ms"] - fail_ev["t_ms"]
            parts.append(text(16, y + 12, t["cancelled"].format(t=delta), size=11 if not mobile else 10.5, color=COLORS["orange"], weight=600))
            y += 16
        note = t["group_exit"].format(t=exit_t)
        if mobile and len(note) > 58:
            split = note.rfind(" ", 0, 58)
            parts.append(text(16, y + 12, note[:split], size=10.5, color=COLORS["caller"], weight=600))
            y += 14
            parts.append(text(16, y + 12, note[split + 1:], size=10.5, color=COLORS["caller"], weight=600))
            y += 16
        else:
            parts.append(text(16, y + 12, note, size=11 if not mobile else 10.5, color=COLORS["caller"], weight=600))
            y += 16
        parts.append(
            f'<line x1="{sx(exit_t):.1f}" y1="{cy_caller + 8:.1f}" x2="{sx(exit_t):.1f}" y2="{y - 4:.1f}" stroke="{COLORS["caller"]}" stroke-width="1" stroke-dasharray="3 3" opacity="0.55"/>'
        )
        return y + 6

    y = draw_panel(
        t["gather_panel"],
        gather,
        ["fast-fail", "slow-fail", "slow-success", "caller"],
        y,
        gather_annotations,
    )
    y = draw_panel(
        t["tg_panel"],
        taskgroup,
        ["fail-a", "fail-b", "innocent-slow", "caller"],
        y,
        taskgroup_annotations,
    )

    # axis
    y += 16
    for ms in range(0, int(t_max) + 1, 100):
        parts.append(
            f'<line x1="{sx(ms):.1f}" y1="{y:.1f}" x2="{sx(ms):.1f}" y2="{y + 5:.1f}" stroke="{COLORS["muted"]}" stroke-width="1"/>'
        )
        parts.append(text(sx(ms), y + 18, f"{ms}", size=10, color=COLORS["muted"], anchor="middle"))
    parts.append(text(16, y + 18, t["ms"], size=10, color=COLORS["muted"]))
    y += 30

    # legend
    legend = [
        (COLORS["blue"], t["legend_start"], 0.35),
        (COLORS["red"], t["legend_fail"], 1),
        (COLORS["green"], t["legend_success"], 1),
        (COLORS["purple"], t["legend_cancel"], 0.75),
    ]
    lx = 16
    for color, label, opacity in legend:
        parts.append(f'<rect x="{lx}" y="{y - 9}" width="14" height="9" fill="{color}" opacity="{opacity}" rx="2"/>')
        parts.append(text(lx + 19, y, label, size=10.5, color=COLORS["muted"]))
        lx += 19 + len(label) * (5.4 if mobile else 6.2) + 18
    y += 18

    source = t["source"].format(date=measured_at or "—")
    if mobile and len(source) > 70:
        mid = len(source) // 2
        split = source.rfind(" ", 0, mid + 15)
        parts.append(text(16, y, source[:split], size=9.5, color=COLORS["muted"]))
        y += 13
        parts.append(text(16, y, source[split + 1:], size=9.5, color=COLORS["muted"]))
        y += 8
    else:
        parts.append(text(16, y, source, size=10, color=COLORS["muted"]))
    y += 12

    height = int(y + 4)
    body = "\n".join(parts)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img">\n'
        f'<rect width="100%" height="100%" fill="white"/>\n{body}\n</svg>\n'
    )


def main() -> None:
    CHART_DIR.mkdir(exist_ok=True)
    for lang in ("en", "es"):
        for mobile in (False, True):
            suffix = "-mobile" if mobile else ""
            name = f"asyncio-fanout-failure-timeline-{lang}{suffix}.svg"
            (CHART_DIR / name).write_text(render(lang, mobile), encoding="utf-8", newline="\n")
            print(f"wrote {name}")


if __name__ == "__main__":
    main()
