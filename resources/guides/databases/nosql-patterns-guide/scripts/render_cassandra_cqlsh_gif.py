#!/usr/bin/env python3
"""Render an accelerated terminal replay from the captured Cassandra cqlsh transcript."""

import json
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
SOURCE = RESULTS / "cassandra-query-validation.json"

FPS = 8
W, H = 860, 540
BG = (13, 17, 23)
PANEL = (22, 27, 34)
INK = (230, 237, 243)
MUTED = (139, 148, 158)
GREEN = (63, 185, 80)
RED = (248, 81, 73)
BLUE = (88, 166, 255)
FONT_PATH = "C:/Windows/Fonts/consola.ttf"
FONT = ImageFont.truetype(FONT_PATH, 14)
SMALL = ImageFont.truetype(FONT_PATH, 11)
TITLE = ImageFont.truetype(FONT_PATH, 13)

STRINGS = {
    "en": {
        "suffix": "",
        "title": "cqlsh replay · real Cassandra 5.0 transcript",
        "footer": "Source: cassandra-query-validation.txt — bounded query returns rows; partition-key range is rejected",
    },
    "es": {
        "suffix": ".es",
        "title": "reproducción de cqlsh · transcripción real de Cassandra 5.0",
        "footer": "Fuente: cassandra-query-validation.txt — la query acotada devuelve filas; el rango se rechaza",
    },
}


def wrap_pixels(text, font, width):
    words = text.split()
    lines = []
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if font.getlength(candidate) <= width or not current:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines or [""]


def transcript_sections():
    payload = json.loads(SOURCE.read_text(encoding="utf-8"))
    commands = {item["label"]: item for item in payload["commands"]}
    valid = commands["valid bounded query"]
    invalid = commands["rejected partition-key range"]
    return valid, invalid


def input_lines(cql):
    lines = []
    for index, line in enumerate(cql.strip().splitlines()):
        prefix = "cqlsh> " if index == 0 else "       "
        lines.append((prefix + line.rstrip(), INK, 3))
    lines.append(("", MUTED, 2))
    return lines


def output_lines(stdout, color, delay=1):
    rows = []
    for line in stdout.strip().splitlines():
        rows.append((line.rstrip(), color, delay))
    rows.append(("", MUTED, 2))
    return rows


def error_lines(stderr):
    rows = []
    for raw in stderr.strip().splitlines():
        text = raw.strip()
        text = re.sub(r"^<stdin>:\d+:", "", text)
        for wrapped in wrap_pixels(text, FONT, W - 42):
            rows.append((wrapped, RED, 2))
    return rows


def build_timeline():
    valid, invalid = transcript_sections()
    timeline = []
    timeline.extend(input_lines(valid["cql"]))
    timeline.extend(output_lines(valid["stdout"], GREEN, delay=1))
    timeline.extend(input_lines(invalid["cql"]))
    timeline.extend(error_lines(invalid["stderr"]))
    return timeline


def draw_frame(lines, cursor_line, cursor_on, strings):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, W, 34], fill=PANEL)
    d.ellipse([12, 12, 22, 22], fill=(248, 81, 73))
    d.ellipse([28, 12, 38, 22], fill=(210, 153, 34))
    d.ellipse([44, 12, 54, 22], fill=(63, 185, 80))
    d.text((68, 9), strings["title"], font=TITLE, fill=MUTED)
    y = 48
    for text, color, _ in lines:
        if y > H - 38:
            break
        d.text((18, y), text, font=FONT, fill=color)
        y += 18
    if cursor_on and cursor_line < len(lines):
        text, _, _ = lines[cursor_line]
        x = 18 + FONT.getlength(text) + 3
        cy = 48 + cursor_line * 18 + 2
        if cy < H - 38:
            d.rectangle([x, cy, x + 8, cy + 15], fill=(80, 90, 100))
    d.text((18, H - 24), strings["footer"], font=SMALL, fill=MUTED)
    return img


def render(lang):
    strings = STRINGS[lang]
    timeline = build_timeline()
    visible = []
    frames = []
    cursor_line = 0

    for line_index, item in enumerate(timeline):
        visible.append(item)
        cursor_line = line_index
        for frame_index in range(item[2]):
            frames.append(draw_frame(visible, cursor_line, (frame_index // 3) % 2 == 0, strings))

    for frame_index in range(FPS * 3):
        frames.append(draw_frame(visible, cursor_line, (frame_index // 4) % 2 == 0, strings))

    out = RESULTS / f"cassandra-cqlsh-validation{strings['suffix']}.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=int(1000 / FPS), loop=0, optimize=True)
    print(f"wrote {out} ({out.stat().st_size // 1024} KB, {len(frames)} frames)")


def main():
    if not SOURCE.exists():
        raise SystemExit("run scripts/capture_cassandra_evidence.py first")
    render("en")
    render("es")


if __name__ == "__main__":
    main()
