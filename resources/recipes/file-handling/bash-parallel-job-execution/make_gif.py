"""Renders the joblog-live GIF: an accelerated replay of the real exp1 joblog
filling up in completion order, frame timestamps computed from the actual
Starttime/JobRuntime columns. The content is the real run of 2026-12-10;
only the playback speed (1.5x) is adjusted."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
JOBLOG = HERE / 'evidence' / 'exp1-mixed-batch' / 'joblog.txt'
OUT_CANDIDATES = [
    Path('D:/Proyectos/codigo/stack-practices-web/public/assets/images'),
    HERE.parents[4] / 'stack-practices-web' / 'public' / 'assets' / 'images',
]
OUT = next((p for p in OUT_CANDIDATES if p.exists()), OUT_CANDIDATES[0])

SPEED = 1.5
FPS = 10
W, H = 660, 400
BG = (13, 17, 23)
INK = (230, 237, 243)
MUTED = (139, 148, 158)
GREEN = (63, 185, 80)
RED = (248, 81, 73)
BLUE = (88, 166, 255)
AMBER = (210, 153, 34)

FONT_PATH = 'C:/Windows/Fonts/consola.ttf'
FONT = ImageFont.truetype(FONT_PATH, 15)
FONT_B = ImageFont.truetype(FONT_PATH, 16)
SMALL = ImageFont.truetype(FONT_PATH, 12)

STR = {
    'en': {'title': 'parallel --joblog, replay at 1.5x of the real run — 10 jobs, 4 slots', 'clock': 't = {:4.1f}s'},
    'es': {'title': 'parallel --joblog, replay a 1.5x de la corrida real — 10 jobs, 4 slots', 'clock': 't = {:4.1f}s'},
}


def read_rows():
    rows = []
    for ln in JOBLOG.read_text(encoding='utf-8').splitlines()[1:]:
        p = ln.split('\t')
        if len(p) < 9:
            continue
        rows.append({
            'seq': int(p[0]), 'start': float(p[2]), 'runtime': float(p[3]),
            'exitval': p[6], 'signal': p[7], 'cmd': p[8],
        })
    return rows


def color_for(r):
    if r['signal'] != '0':
        return AMBER
    if r['exitval'] != '0':
        return RED
    return GREEN if r['runtime'] < 1.5 else BLUE


def main():
    rows = read_rows()
    t0 = min(r['start'] for r in rows)
    for r in rows:
        r['done_at'] = r['start'] + r['runtime'] - t0
        r['cmd'] = ' '.join(r['cmd'].split(' ')[-2:]).replace('/tmp/lab/', '')
    end = max(r['done_at'] for r in rows) + 0.6
    nframes = int(end / SPEED * FPS)

    for lang, suffix in (('en', ''), ('es', '.es')):
        t = STR[lang]
        frames = []
        for f in range(nframes):
            now = f / FPS * SPEED
            img = Image.new('RGB', (W, H), BG)
            d = ImageDraw.Draw(img)
            d.text((16, 12), t['title'], font=SMALL, fill=MUTED)
            d.text((W - 90, 12), t['clock'].format(now), font=FONT_B, fill=INK)
            d.text((16, 34), 'Seq Runtime Exitval Signal Command', font=SMALL, fill=MUTED)
            y = 56
            visible = sorted((r for r in rows if r['done_at'] <= now), key=lambda r: r['done_at'])
            for r in visible:
                line = '{:<4}{:>6.2f} {:>7} {:>6}  {}'.format(r['seq'], r['runtime'], r['exitval'], r['signal'], r['cmd'])
                d.text((16, y), line, font=FONT, fill=color_for(r))
                y += 24
            # blink cursor on last line
            if (f // 5) % 2 == 0:
                d.rectangle([16, y + 2, 26, y + 16], fill=(50, 60, 70))
            frames.append(img)
        # hold the final frame a bit longer
        frames.extend([frames[-1]] * FPS)
        out = OUT / f'bash-parallel-joblog-live{suffix}.gif'
        frames[0].save(out, save_all=True, append_images=frames[1:], duration=int(1000 / FPS), loop=0, optimize=True)
        print('wrote', out.name, out.stat().st_size // 1024, 'KB,', len(frames), 'frames')


if __name__ == '__main__':
    main()
