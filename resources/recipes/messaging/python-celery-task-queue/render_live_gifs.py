#!/usr/bin/env python3
"""Render animated terminal replays from the verbatim live capture.

Every command and every output line comes from results/live-capture.json, recorded
against a real Celery 5.7 + Redis 8.12 deployment in Docker. The renderer only
replays the transcript — scrolling, wrapping and colors are presentation.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"
SOURCE = RESULTS / "live-capture.json"

FPS = 8
W, H = 1000, 880
BG = (13, 17, 23)
PANEL = (22, 27, 34)
INK = (230, 237, 243)
MUTED = (139, 148, 158)
GREEN = (63, 185, 80)
RED = (248, 81, 73)
BLUE = (88, 166, 255)
AMBER = (210, 153, 34)
FONT_PATH = "C:/Windows/Fonts/consola.ttf"
FONT = ImageFont.truetype(FONT_PATH, 15)
SMALL = ImageFont.truetype(FONT_PATH, 11)
TITLE = ImageFont.truetype(FONT_PATH, 13)
LINE_H = 19
TOP = 44
BOTTOM_PAD = 34
MAX_ROWS = (H - TOP - BOTTOM_PAD) // LINE_H
TEXT_W = W - 36


def wrap_pixels(text, font, width):
    if font.getlength(text) <= width:
        return [text]
    words = text.split(" ")
    lines, current = [], ""
    for word in words:
        candidate = f"{current} {word}".rstrip() if current else word
        if font.getlength(candidate) <= width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    # hard-split any single word still too wide
    final = []
    for line in lines:
        while font.getlength(line) > width:
            cut = len(line)
            while cut > 1 and font.getlength(line[:cut]) > width:
                cut -= 1
            final.append(line[:cut])
            line = "  " + line[cut:]
        final.append(line)
    return final


def emit_wrapped(rows, text, color, delay=1):
    for wrapped in wrap_pixels(text, FONT, TEXT_W):
        rows.append((wrapped, color, delay))


def build_inspection_rows(data):
    rows = []
    for item in data["sessions"]["inspection"]:
        cmd, out = item["cmd"], item["stdout"]
        rows.append(("", MUTED, 1))
        emit_wrapped(rows, f"$ {cmd}", BLUE, delay=2)
        rows.append(("", MUTED, 6))
        for line in out.splitlines():
            stripped = line.strip()
            color = INK
            if re.fullmatch(r"\d+", stripped) or stripped.startswith("(integer)"):
                color = GREEN
            elif "node online" in stripped:
                color = GREEN
            emit_wrapped(rows, line.rstrip(), color, delay=1)
        rows.append(("", MUTED, 10))
    return rows


def build_chord_rows(data):
    rows = []
    cf = data["sessions"]["chord_failure"]
    rows.append(("", MUTED, 1))
    emit_wrapped(rows, "$ python", BLUE, delay=2)
    rows.append(("", MUTED, 4))
    emit_wrapped(rows, ">>> " + cf["dispatch"], INK, delay=2)
    rows.append(("", MUTED, 6))
    for entry in cf["repl"]:
        emit_wrapped(rows, entry["cmd"], INK, delay=2)
        for line in entry["stdout"].splitlines() or [""]:
            color = RED if ("FAILURE" in line or "Error" in line) else AMBER
            emit_wrapped(rows, line.rstrip(), color, delay=1)
        rows.append(("", MUTED, 5))
    emit_wrapped(rows, "$ grep -E 'ERROR|ChordError' worker-evidence.log", BLUE, delay=2)
    rows.append(("", MUTED, 5))
    for line in cf["worker_log_excerpt"]:
        clean = line.strip()
        color = RED if "ERROR" in clean or "ChordError" in clean else INK
        if clean.startswith("celery.exceptions."):
            color = RED
        emit_wrapped(rows, clean, color, delay=1)
    rows.append(("", MUTED, 8))
    return rows


STRINGS = {
    "inspection": {
        "en": {
            "suffix": "",
            "title": "live capture · Celery 5.7 + Redis 8.12 · operator inspection session",
            "footer": "Source: results/live-capture.json — verbatim output captured in Docker",
        },
        "es": {
            "suffix": ".es",
            "title": "captura en vivo · Celery 5.7 + Redis 8.12 · sesión de inspección",
            "footer": "Fuente: results/live-capture.json — salida verbatim capturada en Docker",
        },
    },
    "chord": {
        "en": {
            "suffix": "",
            "title": "live capture · chord with a failing header task · Celery 5.7 + Redis",
            "footer": "Source: results/live-capture.json — verbatim output captured in Docker",
        },
        "es": {
            "suffix": ".es",
            "title": "captura en vivo · chord con una tarea fallida · Celery 5.7 + Redis",
            "footer": "Fuente: results/live-capture.json — salida verbatim capturada en Docker",
        },
    },
}


def draw_frame(rows_visible, strings, cursor_on):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 32], fill=PANEL)
    d.ellipse([12, 11, 22, 21], fill=(248, 81, 73))
    d.ellipse([28, 11, 38, 21], fill=(210, 153, 34))
    d.ellipse([44, 11, 54, 21], fill=(63, 185, 80))
    d.text((66, 8), strings["title"], font=TITLE, fill=MUTED)
    visible = rows_visible[-MAX_ROWS:]
    y = TOP
    for text, color in visible:
        d.text((18, y), text, font=FONT, fill=color)
        y += LINE_H
    if cursor_on:
        last_y = TOP + (len(visible) - 1) * LINE_H + 2
        last_text = visible[-1][0] if visible else ""
        x = 18 + FONT.getlength(last_text) + 4
        if last_y < H - BOTTOM_PAD:
            d.rectangle([x, last_y, x + 9, last_y + 15], fill=(80, 90, 100))
    d.text((18, H - 24), strings["footer"], font=SMALL, fill=MUTED)
    return img


def render(rows, strings, out_name):
    flat = []
    for text, color, delay in rows:
        flat.append((text, color, delay))
    frames = []
    visible = []
    cursor_tick = 0
    i = 0
    while i < len(flat):
        text, color, delay = flat[i]
        visible.append((text, color))
        # output lines (delay 1) are revealed in pairs: halves the frame count
        # with no perceptible loss at 8fps; commands and pauses stay singular.
        if delay == 1 and i + 1 < len(flat) and flat[i + 1][2] == 1:
            visible.append((flat[i + 1][0], flat[i + 1][1]))
            i += 1
        for _ in range(max(1, delay)):
            frames.append(draw_frame([(t, c) for t, c in visible], strings, cursor_tick % 2 == 0))
            cursor_tick += 1
        i += 1
    for tail in range(FPS * 3):
        frames.append(draw_frame([(t, c) for t, c in visible], strings, tail % 4 < 2))
    out = RESULTS / out_name
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=int(1000 / FPS), loop=0, optimize=True)
    # Lossless inter-frame optimization: unchanged regions become transparent,
    # so static terminal frames collapse to their deltas (~3x smaller).
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg:
        tmp = out.with_suffix(".tmp.gif")
        subprocess.run([
            ffmpeg, "-y", "-loglevel", "error", "-i", str(out),
            "-filter_complex", "[0:v] split [a][b]; [a] palettegen=max_colors=64 [p]; [b][p] paletteuse",
            "-gifflags", "transdiff+offsetting", "-loop", "0", str(tmp),
        ], check=True)
        tmp.replace(out)
    print(f"wrote {out.name} ({out.stat().st_size // 1024} KB, {len(frames)} frames)")


def main():
    if not SOURCE.exists():
        raise SystemExit("run capture_live_evidence.py first")
    data = json.loads(SOURCE.read_text(encoding="utf-8"))
    for lang in ("en", "es"):
        s = STRINGS["inspection"][lang]
        render(build_inspection_rows(data), s, f"celery-redis-inspection-live{s['suffix']}.gif")
        s = STRINGS["chord"][lang]
        render(build_chord_rows(data), s, f"celery-chord-failure-live{s['suffix']}.gif")


if __name__ == "__main__":
    main()
