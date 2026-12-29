"""Render the demo GIFs as frame-accurate replays of the measured evidence.

- selfheal GIF replays transcripts/selfheal-live-events.json terminal lines
  at real speed (1x): the whole point is watching the timing contrast, and
  the total clip is ~14s. The printed timestamps are the measured ones from
  the capture run; nothing is scripted or retimed.
- limbo GIF replays transcripts/limbo-pod-samples.json pod tables at 6x:
  the capture spans ~2 minutes of mostly dead time. The on-screen clock
  always shows the real elapsed seconds of the capture; compression only
  removes dead time. The speedup is disclosed in the frame itself.

Both render in EN and ES chrome. Sources stay in the companion; the GIFs
are copied into the web repo assets by the integration step.
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent.parent
TRANSCRIPTS = HERE / "results" / "transcripts"
OUT_DIR = HERE / "results" / "captures"

FONT_PATH = "C:/Windows/Fonts/consola.ttf"
FONT = ImageFont.truetype(FONT_PATH, 15)
FONT_B = ImageFont.truetype(FONT_PATH, 15)
SMALL = ImageFont.truetype(FONT_PATH, 12)
TITLE_F = ImageFont.truetype(FONT_PATH, 13)

BG = (13, 17, 23)
PANEL = (22, 27, 34)
INK = (230, 237, 243)
MUTED = (139, 148, 158)
GREEN = (63, 185, 80)
AMBER = (210, 153, 34)
BLUE = (88, 166, 255)
RED = (248, 81, 73)

STR = {
    "en": {
        "selfheal_title": "live drift self-heal, real measured replay - one mutation, two controllers",
        "limbo_title": "one bad release, real pod timeline replay at 6x - clock shows real elapsed seconds",
        "limbo_title_mobile": "bad release replay 6x, real seconds",
    },
    "es": {
        "selfheal_title": "auto-recuperacion de drift en vivo, replay medido real - una mutacion, dos controladores",
        "limbo_title": "una release mala, replay real del timeline de pods a 6x - el reloj muestra segundos reales",
        "limbo_title_mobile": "release mala replay 6x, segundos reales",
    },
}


def parse_marker(line):
    """Return (seconds, text) for '+N.Ns  ...' lines, else (None, line)."""
    import re
    m = re.match(r"^\+(\d+\.\d)s\s+(.*)$", line)
    if m:
        return float(m.group(1)), m.group(2)
    return None, line


MOBILE_FONT = ImageFont.truetype(FONT_PATH, 13)
MOBILE_FONT_B = ImageFont.truetype(FONT_PATH, 13)
MOBILE_TITLE = ImageFont.truetype(FONT_PATH, 11)

STR_MOBILE = {
    "en": {
        "selfheal_title": "drift self-heal, real measured replay",
        "scale_line": "$ kubectl scale --replicas=1  (x2 namespaces)",
        "git_says": "  git says 3 - both scaled to 1",
    },
    "es": {
        "selfheal_title": "self-heal de drift, replay medido real",
        "scale_line": "$ kubectl scale --replicas=1  (x2 namespaces)",
        "git_says": "  git dice 3 - ambos escalados a 1",
    },
}


def condensed_lines(lines, lang):
    """Mobile variant: same measured timestamps, shorter text."""
    import re
    out = []
    scale_emitted = False
    for ln in lines:
        secs, _ = parse_marker(ln)
        if ln.startswith("$ kubectl"):
            if not scale_emitted:
                out.append(("cmd", STR_MOBILE[lang]["scale_line"]))
                scale_emitted = True
            continue
        if ln.startswith("deployment."):
            continue
        if ln.startswith("  git says"):
            out.append(("plain", STR_MOBILE[lang]["git_says"]))
            continue
        m = re.match(r"^\+(\d+\.\d)s\s+\[(\w+)\] (.*)$", ln)
        if m:
            tool = "argo" if m.group(2) == "argocd" else "flux"
            rest = m.group(3)
            if "spec.replicas back" in rest:
                txt = "spec back to 3"
            elif "drift healed" in rest:
                txt = "3/3 ready - healed"
            else:
                txt = rest
            out.append(("ev", f"+{m.group(1)}s  {tool}: {txt}"))
            continue
        if ln.startswith("  same mutation"):
            m2 = re.search(r"argocd healed in (\d+\.\d)s, flux in (\d+\.\d)s", ln)
            if m2:
                out.append(("final", f"argo healed {m2.group(1)}s - flux {m2.group(2)}s"))
            continue
    return out


def render_selfheal_mobile(lang):
    data = json.loads((TRANSCRIPTS / "selfheal-live-events.json").read_text(encoding="utf-8"))
    lines = condensed_lines(data["terminal_lines"], lang)
    schedule = []
    t = 0.0
    for kind, txt in lines:
        import re
        m = re.match(r"^\+(\d+\.\d)s", txt)
        if m:
            t = float(m.group(1))
        elif kind == "cmd":
            t = t if t else 0.0
        else:
            t = t + 0.3
        schedule.append((t, kind, txt))
    last = max(x[0] for x in schedule)
    end = last + 2.5
    fps = 8
    w, h = 430, 240
    title_h = 26
    frames = []
    for fi in range(int(end * fps) + 1):
        t = fi / fps
        img = Image.new("RGB", (w, h), BG)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, w, title_h], fill=PANEL)
        d.text((8, 7), STR_MOBILE[lang]["selfheal_title"], font=MOBILE_TITLE, fill=MUTED)
        d.text((w - 78, 7), f"{t:4.1f}s", font=MOBILE_TITLE, fill=AMBER)
        y = title_h + 10
        for secs, kind, txt in schedule:
            if secs > t:
                break
            color = INK
            font = MOBILE_FONT
            if kind == "cmd":
                color = BLUE
            elif "spec back" in txt:
                color = AMBER
            elif "healed" in txt and kind == "ev":
                color = GREEN
            elif kind == "plain":
                color = MUTED
            elif kind == "final":
                font = MOBILE_FONT_B
            d.text((10, y), txt, font=font, fill=color)
            y += 21
        frames.append(img)
    out = OUT_DIR / f"gitops-production-selfheal-live-mobile{'.es' if lang == 'es' else ''}.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:],
                   duration=int(1000 / fps), loop=0, optimize=True)
    print(f"{out.name}: {len(frames)} frames, {out.stat().st_size // 1024}KB")


def render_selfheal(lang):
    data = json.loads((TRANSCRIPTS / "selfheal-live-events.json").read_text(encoding="utf-8"))
    lines = data["terminal_lines"]
    # schedule: command lines appear quickly in sequence, measured lines at
    # their real elapsed time, closing line 1s after the last event
    schedule = []
    t_cmd = 0.0
    for ln in lines:
        secs, _ = parse_marker(ln)
        if secs is not None:
            schedule.append((secs, ln))
            t_cmd = secs
        elif ln.startswith("deployment."):
            schedule.append((max(t_cmd + 0.15, 0.15), ln))
        elif ln.startswith("$"):
            schedule.append((t_cmd + 0.0 if t_cmd == 0 else t_cmd + 0.2, ln))
        else:
            schedule.append((t_cmd + 0.3, ln))
    last_event = max(s for s, _ in schedule)
    end = last_event + 2.5

    fps = 8
    w, h = 1000, 296
    title_h = 34
    frames = []
    n_frames = int(end * fps) + 1
    for fi in range(n_frames):
        t = fi / fps
        img = Image.new("RGB", (w, h), BG)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, w, title_h], fill=PANEL)
        d.text((12, 9), STR[lang]["selfheal_title"], font=TITLE_F, fill=MUTED)
        d.text((w - 110, 9), f"t = {t:4.1f}s", font=TITLE_F, fill=AMBER)
        y = title_h + 14
        for secs, ln in schedule:
            if secs > t:
                break
            color = INK
            if ln.startswith("$"):
                color = BLUE
            elif ln.startswith("deployment."):
                color = MUTED
            elif "spec.replicas back" in ln:
                color = AMBER
            elif "drift healed" in ln:
                color = GREEN
            elif ln.startswith("  same mutation"):
                color = INK
            elif ln.startswith("  git says"):
                color = MUTED
            d.text((16, y), ln, font=FONT_B if "healed" in ln or "same mutation" in ln else FONT, fill=color)
            y += 24
        frames.append(img)
    out = OUT_DIR / f"gitops-production-selfheal-live{'.es' if lang == 'es' else ''}.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:],
                   duration=int(1000 / fps), loop=0, optimize=True)
    print(f"{out.name}: {len(frames)} frames, {out.stat().st_size // 1024}KB")


def render_limbo(lang):
    data = json.loads((TRANSCRIPTS / "limbo-pod-samples.json").read_text(encoding="utf-8"))
    samples = data["samples"]
    t_end = samples[-1]["t"] + 3
    speed = 6.0
    fps = 8
    w, h = 1000, 460
    title_h = 34

    def sample_at(t):
        best = samples[0]
        for s in samples:
            if s["t"] <= t:
                best = s
            else:
                break
        return best

    marks = [
        (data["bad_image_live_at"], "bad image live", RED),
        (data["revert_pushed_at"], "git revert pushed", AMBER),
    ]
    if data.get("recovered_at"):
        marks.append((data["recovered_at"], "workload recovered", GREEN))

    def draw_frame(t, s, w, h, mobile):
        img = Image.new("RGB", (w, h), BG)
        d = ImageDraw.Draw(img)
        d.rectangle([0, 0, w, title_h], fill=PANEL)
        title = STR[lang]["limbo_title_mobile" if mobile else "limbo_title"]
        d.text((12, 9), title, font=TITLE_F, fill=MUTED)
        d.text((w - 130, 9), f"t = +{t:5.1f}s", font=TITLE_F, fill=AMBER)
        y = title_h + 12
        dep = s.get("deploy") or {}
        dep_img, dep_ready = dep.get("image", "?"), dep.get("ready", "?")
        dep_color = GREEN if dep_img != "1.2.0" else AMBER
        if lang == "en":
            dep_line = f"deployment: spec {dep_img}, {dep_ready}/3 ready"
        else:
            dep_line = f"deployment: spec {dep_img}, {dep_ready}/3 listos"
        d.text((16, y), dep_line, font=FONT_B, fill=dep_color)
        y += 26
        if mobile:
            d.text((16, y), f"{'POD':16} {'READY':7} IMAGE", font=SMALL, fill=MUTED)
        else:
            d.text((16, y), f"{'NAME':38} {'READY':7} {'STATUS':10} IMAGE", font=SMALL, fill=MUTED)
        y += 20
        for r in s["pods"]:
            ready = "1/1" if r["ready"] else "0/1"
            bad = r["image"] == "1.2.0"
            color = RED if (bad and not r["ready"]) else (GREEN if r["ready"] else AMBER)
            tag = r["image"]
            note = ""
            if bad and not r["ready"]:
                note = "never ready" if lang == "en" else "nunca ready"
            elif not bad and r["ready"]:
                note = "still serving" if lang == "en" else "sigue sirviendo"
            if mobile:
                short = r["pod"].replace("gitops-demo-", "")
                d.text((16, y), f"{short:16} {ready:7} {tag}", font=FONT, fill=color)
                if note:
                    d.text((300, y), note, font=SMALL, fill=color)
            else:
                d.text((16, y), f"{r['pod']:38} {ready:7} {r['phase']:10} {tag}", font=FONT, fill=color)
                if note:
                    d.text((620, y), note, font=SMALL, fill=color)
            y += 22
        active = [m for m in marks if m[0] <= t]
        if active:
            label, color = active[-1][1], active[-1][2]
            d.text((16, h - 30), f"latest: {label} at +{active[-1][0]:.1f}s", font=FONT_B, fill=color)
        return img

    for mobile, w, h in ((False, 1000, 300), (True, 430, 268)):
        frames = []
        n_frames = int(t_end / speed * fps) + 1
        for fi in range(n_frames):
            t = fi / fps * speed
            frames.append(draw_frame(t, sample_at(t), w, h, mobile))
        suffix = "-mobile" if mobile else ""
        loc = ".es" if lang == "es" else ""
        out = OUT_DIR / f"gitops-production-limbo-replay{suffix}{loc}.gif"
        frames[0].save(out, save_all=True, append_images=frames[1:],
                       duration=int(1000 / fps), loop=0, optimize=True)
        print(f"{out.name}: {len(frames)} frames, {out.stat().st_size // 1024}KB")


def main():
    OUT_DIR.mkdir(exist_ok=True)
    for lang in ("en", "es"):
        render_selfheal(lang)
        render_selfheal_mobile(lang)
        if (TRANSCRIPTS / "limbo-pod-samples.json").exists():
            render_limbo(lang)


if __name__ == "__main__":
    main()
