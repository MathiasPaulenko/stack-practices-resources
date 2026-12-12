"""Generates the rewrite-map SVGs for the interactive rebase recipe.

The values are checked against transcript-main.txt before drawing, so the image
cannot drift silently from the recorded lab output.
"""

from __future__ import annotations

from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
TRANSCRIPT = HERE / 'transcript-main.txt'
OUT_CANDIDATES = [
    Path('D:/Proyectos/codigo/stack-practices-web/public/assets/images'),
    HERE.parents[4] / 'stack-practices-web' / 'public' / 'assets' / 'images',
]
OUT = next((p for p in OUT_CANDIDATES if p.exists()), HERE / 'generated')

FONT = "ui-monospace, SFMono-Regular, Consolas, 'Liberation Mono', monospace"
SANS = "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
BG = '#0d1117'
PANEL = '#161b22'
BORDER = '#30363d'
INK = '#e6edf3'
MUTED = '#8b949e'
GREEN = '#3fb950'
BLUE = '#58a6ff'
PURPLE = '#bc8cff'
RED = '#f85149'
AMBER = '#d29922'

STR = {
    'en': {
        'title': 'Real rewrite map — interactive rebase lab',
        'subtitle': 'Hashes verified against transcript-main.txt · fixed timestamps · git rebase -i HEAD~5',
        'before': 'Before',
        'action': 'Todo action',
        'after': 'Result',
        'kept': 'kept',
        'transient': 'transient',
        'removed': 'removed from final history',
        'footnote': '24726a0 is real but transient: both WIP commits squash into it and produce 837336b. Base f455b13 is unchanged.',
    },
    'es': {
        'title': 'Mapa real de la reescritura — laboratorio de rebase interactivo',
        'subtitle': 'Hashes verificados contra transcript-main.txt · timestamps fijos · git rebase -i HEAD~5',
        'before': 'Antes',
        'action': 'Acción del todo',
        'after': 'Resultado',
        'kept': 'sin tocar',
        'transient': 'transitorio',
        'removed': 'eliminado del historial final',
        'footnote': '24726a0 es real pero transitorio: los dos WIP hacen squash dentro de él y producen 837336b. La base f455b13 no cambia.',
    },
}

ROWS = [
    {
        'before': ['f455b13 Initial project skeleton'],
        'action': 'kept',
        'after': ['f455b13 Initial project skeleton'],
        'color': GREEN,
        'height': 40,
    },
    {
        'before': ['2858a43 Add user model', 'and API endpoints'],
        'action': 'edit + split',
        'after': ['c9bcf25 Add user model', '24726a0 Add user API endpoint (transient)'],
        'color': BLUE,
        'height': 68,
    },
    {
        'before': ['5e56726 WIP: endpoint validation', 'd756684 WIP: endpoint tests', '+ transient 24726a0'],
        'action': 'squash ×2',
        'after': ['837336b Add user API endpoint', 'with validation and tests'],
        'color': PURPLE,
        'height': 82,
    },
    {
        'before': ['7f1747a Add debug logging'],
        'action': 'drop',
        'after': ['removed from final history'],
        'color': RED,
        'height': 40,
    },
    {
        'before': ['0abfe3f Fix typo in endpoint'],
        'action': 'reword',
        'after': ['6cf8907 Rename endpoint id parameter'],
        'color': AMBER,
        'height': 50,
    },
]

FACTS = [
    'f455b13 Initial project skeleton',
    '2858a43 Add user model and API endpoints',
    '5e56726 WIP: endpoint validation',
    'd756684 WIP: endpoint tests',
    '7f1747a Add debug logging',
    '0abfe3f Fix typo in endpoint',
    'c9bcf25 Add user model',
    '[created 24726a0]',
    '837336b Add user API endpoint with validation and tests',
    '6cf8907 Rename endpoint id parameter',
]


def text(x, y, body, size=13, fill=INK, anchor='start', weight=400, family=SANS, opacity=1):
    op = f' opacity="{opacity}"' if opacity != 1 else ''
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" '
            f'font-weight="{weight}" font-family="{family}"{op}>{escape(str(body))}</text>')


def rect(x, y, w, h, fill, stroke='none', rx=3, opacity=1):
    return (f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{rx}" '
            f'fill="{fill}" stroke="{stroke}" opacity="{opacity}"/>')


def line(x1, y1, x2, y2, stroke=BORDER, width=1, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{width}"{d}/>'


def svg(width, height, parts):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}">' + ''.join(parts) + '</svg>')


def wrap(s, width_chars):
    words = s.split()
    lines_out = []
    cur = ''
    for w in words:
        if len(cur) + len(w) + 1 > width_chars:
            lines_out.append(cur)
            cur = w
        else:
            cur = (cur + ' ' + w).strip()
    if cur:
        lines_out.append(cur)
    return lines_out


def localized_row(row, lang):
    out = dict(row)
    if lang == 'es':
        out['action'] = {'kept': 'sin tocar'}.get(row['action'], row['action'])
        out['after'] = [STR['es']['removed'] if v == 'removed from final history' else v.replace('transient', 'transitorio') for v in row['after']]
    return out


def pill(x, y, w, label, color, size=12.5):
    return [
        rect(x, y, w, 26, '#21262d', stroke=color, rx=13),
        text(x + w / 2, y + 17.5, label, size=size, fill=color, anchor='middle', weight=700, family=FONT),
    ]


def desktop(lang):
    t = STR[lang]
    width, height = 900, 474
    parts = [rect(0, 0, width, height, BG, rx=8)]
    parts.append(text(18, 30, t['title'], size=16, weight=700))
    parts.append(text(18, 52, t['subtitle'], size=12, fill=MUTED, family=FONT))

    y = 74
    parts.append(text(28, y, t['before'], size=12, fill=MUTED, weight=700, family=FONT))
    parts.append(text(410, y, t['action'], size=12, fill=MUTED, anchor='middle', weight=700, family=FONT))
    parts.append(text(545, y, t['after'], size=12, fill=MUTED, weight=700, family=FONT))
    parts.append(line(18, y + 10, width - 18, y + 10))

    y = 92
    for raw in ROWS:
        row = localized_row(raw, lang)
        h = row['height']
        parts.append(rect(14, y, width - 28, h, PANEL, stroke=BORDER, rx=6))
        line_y = y + h / 2 - (len(row['before']) - 1) * 8
        for i, value in enumerate(row['before']):
            parts.append(text(28, line_y + i * 17, value, size=12.5, fill=INK, family=FONT))
        parts.extend(pill(345, y + h / 2 - 13, 130, row['action'], row['color']))
        parts.append(text(505, y + h / 2 + 5, '→', size=18, fill=row['color'], anchor='middle', weight=700, family=FONT))
        result_y = y + h / 2 - (len(row['after']) - 1) * 8
        for i, value in enumerate(row['after']):
            fill = row['color'] if i == len(row['after']) - 1 or row['action'] == 'drop' else INK
            if 'transient' in value or 'transitorio' in value:
                fill = MUTED
            parts.append(text(545, result_y + i * 17, value, size=12.5, fill=fill, family=FONT))
        y += h + 8

    y += 12
    for value in wrap(t['footnote'], 112):
        parts.append(text(18, y, value, size=11.5, fill=MUTED))
        y += 16
    return svg(width, height, parts)


def mobile(lang):
    t = STR[lang]
    width = 380
    rows = [
        ('f455b13 skeleton', t['kept'], ['f455b13 skeleton'], GREEN),
        ('2858a43 model + API', 'edit + split', ['c9bcf25 model', f'+ 24726a0 endpoint ({t["transient"]})'], BLUE),
        ('5e56726 validation + d756684 tests', 'squash ×2', ['837336b endpoint', '+ validation + tests'], PURPLE),
        ('7f1747a debug logging', 'drop', [t['removed']], RED),
        ('0abfe3f typo', 'reword', ['6cf8907 rename', 'endpoint id parameter'], AMBER),
    ]
    parts = [rect(0, 0, width, 560, BG, rx=8)]
    y = 24
    for value in wrap(t['title'], 38):
        parts.append(text(14, y, value, size=13.5, weight=700))
        y += 18
    for value in wrap(t['subtitle'], 44):
        parts.append(text(14, y + 2, value, size=10.5, fill=MUTED, family=FONT))
        y += 14
    y += 14

    for before, action, after, color in rows:
        h = 32 + max(1, len(after)) * 18
        parts.append(rect(12, y, width - 24, h, PANEL, stroke=BORDER, rx=6))
        parts.append(text(22, y + 21, before, size=11.5, fill=INK, family=FONT))
        parts.extend(pill(22, y + 30, 108, action, color, size=10.5))
        result_y = y + 47
        for i, value in enumerate(after):
            fill = color if i == len(after) - 1 or action == 'drop' else INK
            if t['transient'] in value:
                fill = MUTED
            parts.append(text(145, result_y + i * 17, value, size=10.5, fill=fill, family=FONT))
        y += h + 9

    y += 8
    for value in wrap(t['footnote'], 54):
        parts.append(text(14, y, value, size=10.5, fill=MUTED))
        y += 14
    return svg(width, y + 10, parts)


def verify_facts():
    source = TRANSCRIPT.read_text(encoding='utf-8')
    missing = [fact for fact in FACTS if fact not in source]
    if missing:
        raise SystemExit(f'transcript-main.txt is missing expected facts: {missing}')


def main():
    verify_facts()
    OUT.mkdir(parents=True, exist_ok=True)
    for lang, suffix in (('en', ''), ('es', '.es')):
        (OUT / f'git-rebase-rewrite-map{suffix}.svg').write_text(desktop(lang), encoding='utf-8', newline='\n')
        (OUT / f'git-rebase-rewrite-map-mobile{suffix}.svg').write_text(mobile(lang), encoding='utf-8', newline='\n')
    print(f'wrote rewrite-map SVGs to {OUT}')


if __name__ == '__main__':
    main()
