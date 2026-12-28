"""Render the SVG evidence figures from the measured drill dataset.

Outputs localized EN/ES SVGs into lab/figures/. Dates inside the figures come
from methodology.json (measuredAt), never from the render date.
"""
import csv
import json
import math
import statistics
from pathlib import Path

LAB = Path(__file__).resolve().parent.parent
RESULTS = LAB / "results"
FIGURES = LAB / "figures"

INK = "#172033"
MUTED = "#5d6b82"
GRID = "#d0d5dd"
FONT = "Inter,Arial,sans-serif"
MONO = "Consolas,Menlo,monospace"
ARGO = "#175cd3"
FLUX = "#f79009"
BAD = "#d92d20"
OK = "#12b76a"

S = {
    "en": {
        "drift_title": "Self-healing speed is a design difference, not a setting",
        "drift_sub": "Seconds from kubectl scale to spec restored (3 replicas) · {date}",
        "drift_left": "isolated mutation, quiet revision",
        "drift_right": "mutations every 15-20 s",
        "drift_left_note": "Argo CD reacts through its watch in well under a second. Flux waits for its 10 s reconcile.",
        "drift_right_note": "After repeated mutations Argo CD suppressed same-SHA re-syncs with growing backoff; the last one never fired within 120 s. Flux did not degrade.",
        "suppressed": "no correction within 120 s",
        "median": "median",
        "commit_title": "Commit-to-converge: Flux pays for its two-stage pipeline",
        "commit_sub": "Seconds from git push to revision detected, and to new version ready · {date}",
        "detected": "detected",
        "ready": "ready",
        "rollback_title": "One bad release, two recovery timelines",
        "rollback_sub": "Readiness-failing release 1.2.0, then git revert · {date}",
        "rb_pushed": "bad push",
        "rb_applied": "applied",
        "rb_degraded": "degraded",
        "rb_revert": "revert push",
        "rb_recovered": "recovered",
        "never": "never recorded",
        "seconds": "seconds",
    },
    "es": {
        "drift_title": "La velocidad de self-healing es de diseño, no de configuración",
        "drift_sub": "Segundos desde kubectl scale hasta spec restaurado (3 réplicas) · {date}",
        "drift_left": "mutación aislada, revisión en reposo",
        "drift_right": "mutaciones cada 15-20 s",
        "drift_left_note": "Argo CD reacciona por su watch en menos de un segundo. Flux espera su reconcile de 10 s.",
        "drift_right_note": "Tras mutaciones repetidas Argo CD suprimió los re-sync al mismo SHA con backoff creciente; el último no llegó en 120 s. Flux no se degradó.",
        "suppressed": "sin corrección en 120 s",
        "median": "mediana",
        "commit_title": "Commit-to-converge: Flux paga su pipeline de dos etapas",
        "commit_sub": "Segundos desde git push a revisión detectada y a nueva versión lista · {date}",
        "detected": "detectado",
        "ready": "lista",
        "rollback_title": "Una release mala, dos cronologías de recuperación",
        "rollback_sub": "Release 1.2.0 con readiness rota, luego git revert · {date}",
        "rb_pushed": "push malo",
        "rb_applied": "aplicada",
        "rb_degraded": "degradado",
        "rb_revert": "push revert",
        "rb_recovered": "recuperado",
        "never": "no registrado",
        "seconds": "segundos",
    },
}

TOOLS = [("argocd", "Argo CD", ARGO), ("flux", "Flux", FLUX)]


def esc(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt(v, locale):
    s = f"{v:g}"
    return s.replace(".", ",") if locale == "es" else s


def text(x, y, content, size=13, fill=INK, anchor="start", weight="normal", family=FONT):
    return (f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" '
            f'fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{esc(content)}</text>')


def read_csv(name):
    with open(RESULTS / name, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def log_scale(v, lo, hi, pixel_lo, pixel_hi):
    return pixel_lo + (math.log10(v) - math.log10(lo)) / (math.log10(hi) - math.log10(lo)) * (pixel_hi - pixel_lo)


def stats(values):
    vals = sorted(v for v in values if v is not None)
    if not vals:
        return None, None
    med = statistics.median(vals)
    p95 = vals[min(len(vals) - 1, math.ceil(len(vals) * 0.95) - 1)]
    return med, p95


def render_drift(locale):
    t = S[locale]
    date = methodology_date()
    isolated = read_csv("drift.csv")
    repeated = read_csv("drift-repeated-mutations.csv")
    width, height = 960, 610
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
           f'<rect width="{width}" height="{height}" fill="white"/>']
    svg.append(text(40, 42, t["drift_title"], size=20, weight="bold"))
    svg.append(text(40, 66, t["drift_sub"].format(date=date), size=13, fill=MUTED))

    lo, hi = 0.05, 200
    plot_lo, plot_hi = 110, 460

    def y(v):
        return plot_hi - (math.log10(max(v, lo)) - math.log10(lo)) / (math.log10(hi) - math.log10(lo)) * (plot_hi - plot_lo)

    for tick in [0.1, 1, 10, 100]:
        yy = y(tick)
        svg.append(f'<line x1="70" y1="{yy:.1f}" x2="920" y2="{yy:.1f}" stroke="{GRID}" stroke-width="1"/>')
        svg.append(text(60, yy + 4, f"{fmt(tick, locale)}s", size=11, fill=MUTED, anchor="end", family=MONO))

    panels = [
        (t["drift_left"], isolated, 100, 460, t["drift_left_note"]),
        (t["drift_right"], repeated, 520, 880, t["drift_right_note"]),
    ]
    for title, rows, x0, x1, note in panels:
        mid = (x0 + x1) / 2
        svg.append(text(mid, 100, title, size=14, weight="bold", anchor="middle"))
        for idx, (key, label, color) in enumerate(TOOLS):
            cx = mid - 80 + idx * 160
            vals = []
            for row in rows:
                if row["tool"] != key:
                    continue
                sec = row.get("seconds") or ""
                if sec == "" or sec is None:
                    svg.append(f'<line x1="{cx-14}" y1="{y(120):.1f}" x2="{cx+14}" y2="{y(120):.1f}" stroke="{BAD}" stroke-width="3"/>')
                    svg.append(text(cx, y(120) - 8, "×", size=16, fill=BAD, anchor="middle", weight="bold"))
                    svg.append(text(cx, y(120) + 22, t["suppressed"], size=10, fill=BAD, anchor="middle"))
                    continue
                v = float(sec)
                vals.append(v)
                jitter = ((int(row["iteration"]) * 37) % 11) - 5
                svg.append(f'<circle cx="{cx + jitter}" cy="{y(v):.1f}" r="5" fill="{color}" fill-opacity="0.75"/>')
            med, p95 = stats(vals)
            if med is not None:
                svg.append(f'<line x1="{cx-22}" y1="{y(med):.1f}" x2="{cx+22}" y2="{y(med):.1f}" stroke="{INK}" stroke-width="2.5"/>')
                svg.append(text(cx + 28, y(med) + 4, f"{fmt(med, locale)}s", size=11, fill=INK, family=MONO))
            svg.append(text(cx, 486, label, size=13, anchor="middle", weight="bold", fill=color))
        # wrap the note
        words = note.split()
        lines, cur = [], ""
        for w in words:
            if len(cur) + len(w) > 56:
                lines.append(cur)
                cur = w
            else:
                cur = f"{cur} {w}".strip()
        lines.append(cur)
        for li, line in enumerate(lines[:4]):
            svg.append(text(mid, 512 + li * 15, line, size=11, fill=MUTED, anchor="middle"))

    svg.append(text(40, height - 12, "kind lab · kubernetes v1.37.0 · argocd v3.6.7 · flux v2.10.x · N=8 isolated, N=6 repeated per tool", size=10.5, fill=MUTED, family=MONO))
    svg.append("</svg>")
    return "\n".join(svg)


def render_commit(locale):
    t = S[locale]
    date = methodology_date()
    rows = read_csv("commit-to-converge.csv")
    width, height = 960, 480
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
           f'<rect width="{width}" height="{height}" fill="white"/>']
    svg.append(text(40, 42, t["commit_title"], size=20, weight="bold"))
    svg.append(text(40, 66, t["commit_sub"].format(date=date), size=13, fill=MUTED))

    data = {}
    for key, label, color in TOOLS:
        det = [float(r["detected_seconds"]) for r in rows if r["tool"] == key and r["detected_seconds"] not in ("", None)]
        conv = [float(r["converged_seconds"]) for r in rows if r["tool"] == key and r["converged_seconds"] not in ("", None)]
        data[key] = (det, conv)

    maxv = max(max(d + c) for d, c in data.values() if d and c) * 1.15
    plot_lo, plot_hi = 100, 400

    def y(v):
        return plot_hi - v / maxv * (plot_hi - plot_lo)

    for tick in range(0, int(maxv) + 1, 10):
        yy = y(tick)
        svg.append(f'<line x1="70" y1="{yy:.1f}" x2="920" y2="{yy:.1f}" stroke="{GRID}"/>')
        svg.append(text(60, yy + 4, f"{tick}s", size=11, fill=MUTED, anchor="end", family=MONO))

    groups = [(t["detected"], 0), (t["ready"], 1)]
    for gi, (glabel, stage) in enumerate(groups):
        gx = 200 + gi * 400
        svg.append(text(gx + 120, 100, glabel, size=14, weight="bold", anchor="middle"))
        for idx, (key, label, color) in enumerate(TOOLS):
            vals = data[key][stage]
            cx = gx + idx * 130
            for vi, v in enumerate(vals):
                jitter = ((vi * 37) % 13) - 6
                svg.append(f'<circle cx="{cx + jitter}" cy="{y(v):.1f}" r="5" fill="{color}" fill-opacity="0.75"/>')
            if vals:
                med, p95 = stats(vals)
                svg.append(f'<line x1="{cx-24}" y1="{y(med):.1f}" x2="{cx+24}" y2="{y(med):.1f}" stroke="{INK}" stroke-width="2.5"/>')
                svg.append(text(cx + 30, y(med) + 4, f"{t['median']} {fmt(med, locale)}s", size=11, family=MONO))
                svg.append(text(cx + 30, y(p95) + 4, f"p95 {fmt(p95, locale)}s", size=10, fill=MUTED, family=MONO))
                svg.append(f'<line x1="{cx-14}" y1="{y(p95):.1f}" x2="{cx+14}" y2="{y(p95):.1f}" stroke="{MUTED}" stroke-width="1.5"/>')
            svg.append(text(cx, 430, label, size=13, anchor="middle", weight="bold", fill=color))
    svg.append(text(40, height - 12, f"kind lab · N=6 pushes per tool · {t['seconds']} from push", size=10.5, fill=MUTED, family=MONO))
    svg.append("</svg>")
    return "\n".join(svg)


def render_rollback(locale):
    t = S[locale]
    date = methodology_date()
    timeline = json.loads((RESULTS / "rollback-timeline.json").read_text(encoding="utf-8"))
    width, height = 960, 420
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
           f'<rect width="{width}" height="{height}" fill="white"/>']
    svg.append(text(40, 42, t["rollback_title"], size=20, weight="bold"))
    svg.append(text(40, 66, t["rollback_sub"].format(date=date), size=13, fill=MUTED))

    events = {}
    for key, label, color in TOOLS:
        bad = timeline["phases"]["bad_release"][key]
        rev = timeline["phases"]["revert"][key]
        events[key] = [
            (t["rb_pushed"], 0, INK),
            (t["rb_applied"], bad["applied"], color),
            (t["rb_degraded"], bad["degraded"], BAD),
            (t["rb_revert"], "revert", INK),
            (t["rb_recovered"], rev["recovered"], OK),
        ]
    revert_offset = None
    # compute absolute times: revert push happened after degraded detection; use measured gaps
    # we only know per-phase seconds relative to each push, so draw two lanes per tool:
    # lane A: bad push timeline; lane B: revert timeline.
    maxv = 0.0
    for key in events:
        for _, v, _ in events[key]:
            if isinstance(v, (int, float)):
                maxv = max(maxv, v)
    maxv = maxv * 1.2 if maxv else 100
    x_lo, x_hi = 170, 900

    def x(v):
        return x_lo + v / maxv * (x_hi - x_lo)

    lanes = [("argocd", "Argo CD", ARGO, 150, 260), ("flux", "Flux", FLUX, 300, 400 - 10)]
    row_h = 110
    y0 = 130
    for li, (key, label, color) in enumerate(TOOLS):
        base = y0 + li * row_h
        svg.append(text(150, base - 22, label, size=14, weight="bold", fill=color, anchor="end"))
        for stage, stage_label, yoff in [("bad_release", t["rb_pushed"], 0), ("revert", t["rb_revert"], 34)]:
            yy = base + yoff
            svg.append(text(150, yy + 4, stage_label, size=11, fill=MUTED, anchor="end"))
            svg.append(f'<line x1="{x_lo}" y1="{yy}" x2="{x_hi}" y2="{yy}" stroke="{GRID}" stroke-width="1.5"/>')
            vals = timeline["phases"][stage][key]
            seq = []
            if stage == "bad_release":
                seq = [(t["rb_applied"], vals.get("applied"), color), (t["rb_degraded"], vals.get("degraded"), BAD)]
            else:
                seq = [(t["rb_recovered"], vals.get("recovered"), OK)]
            svg.append(f'<circle cx="{x(0)}" cy="{yy}" r="4" fill="{INK}"/>')
            for lab2, v, c in seq:
                if v is None:
                    svg.append(text(x_hi - 5, yy - 8, f"{lab2}: {t['never']}", size=10.5, fill=BAD, anchor="end"))
                    continue
                svg.append(f'<circle cx="{x(v):.1f}" cy="{yy}" r="5" fill="{c}"/>')
                svg.append(text(x(v), yy - 10, f"{lab2} {fmt(v, locale)}s", size=10.5, fill=c, anchor="middle"))
    for tick in range(0, int(maxv) + 1, 30):
        xx = x(tick)
        svg.append(text(xx, y0 + 2 * row_h - 20, f"{tick}s", size=10, fill=MUTED, anchor="middle", family=MONO))
    svg.append(text(40, height - 12, f"kind lab · progressDeadlineSeconds=30 · {t['seconds']} since each push", size=10.5, fill=MUTED, family=MONO))
    svg.append("</svg>")
    return "\n".join(svg)


def wrap(note, width_chars):
    words = note.split()
    lines, cur = [], ""
    for w in words:
        if len(cur) + len(w) > width_chars:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    lines.append(cur)
    return lines


def render_drift_mobile(locale):
    t = S[locale]
    date = methodology_date()
    isolated = read_csv("drift.csv")
    repeated = read_csv("drift-repeated-mutations.csv")
    width, height = 430, 640
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
           f'<rect width="{width}" height="{height}" fill="white"/>']
    for li, line in enumerate(wrap(t["drift_title"], 34)):
        svg.append(text(24, 34 + li * 20, line, size=16, weight="bold"))
    svg.append(text(24, 34 + 2 * 20 + 6, t["drift_sub"].format(date=date), size=10, fill=MUTED))

    lo, hi = 0.05, 200
    panels = [
        (t["drift_left"], isolated, t["drift_left_note"], 96),
        (t["drift_right"], repeated, t["drift_right_note"], 96 + 262),
    ]
    for title, rows, note, top in panels:
        plot_lo, plot_hi = top + 18, top + 176

        def y(v, plo=plot_lo, phi=plot_hi):
            return phi - (math.log10(max(v, lo)) - math.log10(lo)) / (math.log10(hi) - math.log10(lo)) * (phi - plo)

        svg.append(text(width / 2, top, title, size=13, weight="bold", anchor="middle"))
        for tick in [0.1, 1, 10, 100]:
            yy = y(tick)
            svg.append(f'<line x1="46" y1="{yy:.1f}" x2="410" y2="{yy:.1f}" stroke="{GRID}" stroke-width="1"/>')
            svg.append(text(40, yy + 3, f"{fmt(tick, locale)}s", size=9, fill=MUTED, anchor="end", family=MONO))
        for idx, (key, label, color) in enumerate(TOOLS):
            cx = width / 2 - 85 + idx * 170
            vals = []
            for row in rows:
                if row["tool"] != key:
                    continue
                sec = row.get("seconds") or ""
                if sec == "":
                    svg.append(f'<line x1="{cx-11}" y1="{y(120):.1f}" x2="{cx+11}" y2="{y(120):.1f}" stroke="{BAD}" stroke-width="3"/>')
                    svg.append(text(cx, y(120) - 7, "×", size=14, fill=BAD, anchor="middle", weight="bold"))
                    svg.append(text(cx, y(120) + 18, t["suppressed"], size=8.5, fill=BAD, anchor="middle"))
                    continue
                v = float(sec)
                vals.append(v)
                jitter = ((int(row["iteration"]) * 37) % 11) - 5
                svg.append(f'<circle cx="{cx + jitter}" cy="{y(v):.1f}" r="4.5" fill="{color}" fill-opacity="0.75"/>')
            med, _ = stats(vals)
            if med is not None:
                svg.append(f'<line x1="{cx-18}" y1="{y(med):.1f}" x2="{cx+18}" y2="{y(med):.1f}" stroke="{INK}" stroke-width="2.5"/>')
                svg.append(text(cx + 22, y(med) + 3, f"{fmt(med, locale)}s", size=9.5, fill=INK, family=MONO))
            svg.append(text(cx, top + 196, label, size=12, anchor="middle", weight="bold", fill=color))
        for li, line in enumerate(wrap(note, 62)[:3]):
            svg.append(text(width / 2, top + 214 + li * 13, line, size=9.5, fill=MUTED, anchor="middle"))

    svg.append(text(24, height - 10, "kind lab · N=8/6 per tool · 2026-12-28", size=9, fill=MUTED, family=MONO))
    svg.append("</svg>")
    return "\n".join(svg)


def render_commit_mobile(locale):
    t = S[locale]
    date = methodology_date()
    rows = read_csv("commit-to-converge.csv")
    width, height = 430, 560
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
           f'<rect width="{width}" height="{height}" fill="white"/>']
    for li, line in enumerate(wrap(t["commit_title"], 36)):
        svg.append(text(24, 34 + li * 20, line, size=16, weight="bold"))
    svg.append(text(24, 34 + 2 * 20 + 6, t["commit_sub"].format(date=date), size=10, fill=MUTED))

    data = {}
    for key, label, color in TOOLS:
        det = [float(r["detected_seconds"]) for r in rows if r["tool"] == key and r["detected_seconds"] not in ("", None)]
        conv = [float(r["converged_seconds"]) for r in rows if r["tool"] == key and r["converged_seconds"] not in ("", None)]
        data[key] = (det, conv)
    maxv = max(max(d + c) for d, c in data.values() if d and c) * 1.15

    groups = [(t["detected"], 0, 100), (t["ready"], 1, 100 + 214)]
    for glabel, stage, top in groups:
        plot_lo, plot_hi = top + 12, top + 160

        def y(v, plo=plot_lo, phi=plot_hi):
            return phi - v / maxv * (phi - plo)

        svg.append(text(width / 2, top, glabel, size=13, weight="bold", anchor="middle"))
        for tick in range(0, int(maxv) + 1, 10):
            yy = y(tick)
            svg.append(f'<line x1="46" y1="{yy:.1f}" x2="410" y2="{yy:.1f}" stroke="{GRID}"/>')
            svg.append(text(40, yy + 3, f"{tick}s", size=9, fill=MUTED, anchor="end", family=MONO))
        for idx, (key, label, color) in enumerate(TOOLS):
            vals = data[key][stage]
            cx = width / 2 - 85 + idx * 170
            for vi, v in enumerate(vals):
                jitter = ((vi * 37) % 13) - 6
                svg.append(f'<circle cx="{cx + jitter}" cy="{y(v):.1f}" r="4.5" fill="{color}" fill-opacity="0.75"/>')
            if vals:
                med, p95 = stats(vals)
                svg.append(f'<line x1="{cx-18}" y1="{y(med):.1f}" x2="{cx+18}" y2="{y(med):.1f}" stroke="{INK}" stroke-width="2.5"/>')
                svg.append(text(cx + 22, y(med) + 3, f"{fmt(med, locale)}s", size=9.5, family=MONO))
            svg.append(text(cx, top + 178, label, size=12, anchor="middle", weight="bold", fill=color))

    svg.append(text(24, height - 10, f"kind lab · N=6 per tool · {t['seconds']}", size=9, fill=MUTED, family=MONO))
    svg.append("</svg>")
    return "\n".join(svg)


def render_rollback_mobile(locale):
    t = S[locale]
    date = methodology_date()
    timeline = json.loads((RESULTS / "rollback-timeline.json").read_text(encoding="utf-8"))
    width, height = 430, 520
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
           f'<rect width="{width}" height="{height}" fill="white"/>']
    for li, line in enumerate(wrap(t["rollback_title"], 36)):
        svg.append(text(24, 34 + li * 20, line, size=16, weight="bold"))
    svg.append(text(24, 34 + 2 * 20 + 6, t["rollback_sub"].format(date=date), size=10, fill=MUTED))

    maxv = 0.0
    for key, _, _ in TOOLS:
        for stage in ("bad_release", "revert"):
            for v in timeline["phases"][stage][key].values():
                if isinstance(v, (int, float)):
                    maxv = max(maxv, v)
    maxv *= 1.25
    x_lo, x_hi = 96, 400

    def x(v):
        return x_lo + v / maxv * (x_hi - x_lo)

    y0 = 116
    row_h = 96
    for li, (key, label, color) in enumerate(TOOLS):
        base = y0 + li * (row_h + 90)
        svg.append(text(width / 2, base - 14, label, size=13, weight="bold", fill=color, anchor="middle"))
        for stage, stage_label, yoff in [("bad_release", t["rb_pushed"], 0), ("revert", t["rb_revert"], 40)]:
            yy = base + yoff
            svg.append(text(x_lo - 8, yy + 3, stage_label, size=9, fill=MUTED, anchor="end"))
            svg.append(f'<line x1="{x_lo}" y1="{yy}" x2="{x_hi}" y2="{yy}" stroke="{GRID}" stroke-width="1.5"/>')
            vals = timeline["phases"][stage][key]
            seq = [(t["rb_applied"], vals.get("applied"), color), (t["rb_degraded"], vals.get("degraded"), BAD)] if stage == "bad_release" else [(t["rb_recovered"], vals.get("recovered"), OK)]
            svg.append(f'<circle cx="{x(0)}" cy="{yy}" r="3.5" fill="{INK}"/>')
            for lab2, v, c in seq:
                if v is None:
                    svg.append(text(x_hi - 4, yy + 16, f"{lab2}: {t['never']}", size=9, fill=BAD, anchor="end"))
                    continue
                svg.append(f'<circle cx="{x(v):.1f}" cy="{yy}" r="4.5" fill="{c}"/>')
                svg.append(text(x(v), yy - 8, f"{fmt(v, locale)}s", size=9.5, fill=c, anchor="middle"))
        for tick in range(0, int(maxv) + 1, 15):
            xx = x(tick)
            svg.append(text(xx, base + 40 + 22, f"{tick}s", size=8.5, fill=MUTED, anchor="middle", family=MONO))

    svg.append(text(24, height - 10, f"kind lab · progressDeadlineSeconds=30 · {t['seconds']}", size=9, fill=MUTED, family=MONO))
    svg.append("</svg>")
    return "\n".join(svg)


def methodology_date():
    data = json.loads((RESULTS / "methodology.json").read_text(encoding="utf-8"))
    return data["measuredAt"]


def main():
    FIGURES.mkdir(exist_ok=True)
    for locale in ("en", "es"):
        (FIGURES / f"drift-correction-times.{locale}.svg").write_text(render_drift(locale), encoding="utf-8")
        (FIGURES / f"commit-to-converge.{locale}.svg").write_text(render_commit(locale), encoding="utf-8")
        (FIGURES / f"rollback-timeline.{locale}.svg").write_text(render_rollback(locale), encoding="utf-8")
        (FIGURES / f"drift-correction-times-mobile.{locale}.svg").write_text(render_drift_mobile(locale), encoding="utf-8")
        (FIGURES / f"commit-to-converge-mobile.{locale}.svg").write_text(render_commit_mobile(locale), encoding="utf-8")
        (FIGURES / f"rollback-timeline-mobile.{locale}.svg").write_text(render_rollback_mobile(locale), encoding="utf-8")
    print("figures written to", FIGURES)


if __name__ == "__main__":
    main()
