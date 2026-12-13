from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'results' / 'charts'
FONT = "Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

C = {
    'ink': '#172033',
    'muted': '#617086',
    'line': '#d9e1ec',
    'blue': '#2563eb',
    'blue_soft': '#eff6ff',
    'orange': '#b45309',
    'orange_soft': '#fff7ed',
    'green': '#15803d',
    'green_soft': '#f0fdf4',
    'dark': '#111827',
    'white': '#ffffff',
}


def text(x, y, value, size=13, fill=None, anchor='start', weight=400, family=FONT):
    return (
        f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill or C["ink"]}" '
        f'text-anchor="{anchor}" font-weight="{weight}" font-family="{family}">{escape(value)}</text>'
    )


def node(x, y, w, h, label, caption):
    return ''.join([
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{C["blue_soft"]}" stroke="{C["blue"]}" stroke-width="1.6"/>',
        text(x + w / 2, y + 31, label, 20, C['ink'], 'middle', 700, MONO),
        text(x + w / 2, y + h - 10, caption, 10.5, C['muted'], 'middle', 500),
    ])


def marker_name(color):
    if color == C['orange']:
        return 'orangeArrow'
    if color == C['green']:
        return 'greenArrow'
    return 'blueArrow'


def arrow(x1, y1, x2, y2, color=None, dashed=False):
    color = color or C['blue']
    dash = ' stroke-dasharray="6 6"' if dashed else ''
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="1.8" marker-end="url(#{marker_name(color)})"{dash}/>'


def defs():
    markers = []
    for name, color in [('blueArrow', C['blue']), ('orangeArrow', C['orange']), ('greenArrow', C['green'])]:
        markers.append(f'<marker id="{name}" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto" markerUnits="strokeWidth"><path d="M0,0 L0,6 L9,3 z" fill="{color}"/></marker>')
    return '<defs>' + ''.join(markers) + '</defs>'


def outcome_card(x, y, w, h, kind, title, explanation, output, compact=False):
    color = C['orange'] if kind == 'naive' else C['green']
    soft = C['orange_soft'] if kind == 'naive' else C['green_soft']
    chip_y = y + (49 if compact else 55)
    chip_h = 27 if compact else 29
    return ''.join([
        f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{soft}" stroke="{color}" stroke-width="1.6"/>',
        text(x + 18, y + 24, title, 14 if compact else 15, color, 'start', 700),
        text(x + 18, y + (43 if compact else 46), explanation, 11.2 if compact else 12.5, C['muted'], 'start', 500),
        f'<rect x="{x + 14}" y="{chip_y}" width="{w - 28}" height="{chip_h}" rx="6" fill="{C["dark"]}"/>',
        text(x + 24, chip_y + (18 if compact else 19), output, 9.1 if compact else 10.2, C['white'], 'start', 500, MONO),
    ])


def svg_shell(width, height, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">\n'
        + defs()
        + f'<rect width="{width}" height="{height}" fill="#ffffff"/>'
        + body
        + '\n</svg>\n'
    )


def labels(lang):
    es = lang == 'es'
    return {
        'title': 'Rehacer después de una nueva rama' if es else 'Redo after a new branch',
        'mobile_title': 'Rehacer tras una nueva rama' if es else 'Redo after a new branch',
        'subtitle': 'Escribir después de deshacer debe invalidar la instantánea redo obsoleta.' if es else 'Typing after undo must invalidate the stale redo snapshot.',
        'subtitle_lines': ['Escribir después de deshacer debe invalidar', 'la instantánea redo obsoleta.'] if es else ['Typing after undo must invalidate', 'the stale redo snapshot.'],
        'steps': ['1. escribe B', '2. deshacer', '3. escribe C'] if es else ['1. type B', '2. undo', '3. type C'],
        'captions': ['checkpoint', 'documento', 'restaurado', 'nueva rama'] if es else ['checkpoint', 'document', 'restored', 'new branch'],
        'redo_note': 'la pila redo aún guarda AB' if es else 'redo stack still holds AB',
        'mobile_redo_note': 'pila redo: AB' if es else 'redo stack: AB',
        'naive': ('Redo ingenuo', 'reutiliza la instantánea obsoleta', 'naive redo after new branch: AB') if es else ('Naive redo', 'reuses the stale snapshot', 'naive redo after new branch: AB'),
        'guarded': ('Redo protegido', 'la nueva rama limpia redo', 'guarded redo after new branch: AC') if es else ('Guarded redo', 'the new branch clears redo', 'guarded redo after new branch: AC'),
        'outcomes': 'Dos resultados posibles de redo' if es else 'Two possible redo outcomes',
        'footer': 'Los valores AB/AC son la salida exacta de node src/failure_lab.js en el companion.' if es else 'The AB/AC values are the exact output of node src/failure_lab.js in the companion.',
        'mobile_footer': 'Valores exactos de node src/failure_lab.js' if es else 'Exact values from node src/failure_lab.js',
    }


def desktop(lang):
    t = labels(lang)
    xs = [60, 250, 440, 630]
    y = 232
    parts = [text(44, 40, t['title'], 24, weight=700), text(44, 66, t['subtitle'], 13, C['muted'])]
    for i, x in enumerate(xs):
        parts.append(node(x, y, 126, 64, ['A', 'AB', 'A', 'AC'][i], t['captions'][i]))
    for i, label in enumerate(t['steps']):
        x1 = xs[i] + 128
        x2 = xs[i + 1] - 4
        parts.append(arrow(x1, y + 32, x2, y + 32))
        parts.append(text((x1 + x2) / 2, y - 12, label, 11.5, C['muted'], 'middle', 600))
    parts.extend([
        f'<rect x="443" y="315" width="180" height="28" rx="14" fill="#f8fafc" stroke="{C["line"]}"/>',
        text(533, 334, t['redo_note'], 10.6, C['muted'], 'middle', 550, MONO),
        arrow(756, 263, 808, 193, C['orange'], dashed=True),
        arrow(756, 266, 808, 389, C['green']),
        outcome_card(812, 137, 248, 112, 'naive', *t['naive']),
        outcome_card(812, 335, 248, 112, 'guarded', *t['guarded']),
        f'<line x1="44" y1="520" x2="1056" y2="520" stroke="{C["line"]}"/>',
        text(44, 552, t['footer'], 12.5, C['muted']),
    ])
    return svg_shell(1100, 620, ''.join(parts))


def mobile(lang):
    t = labels(lang)
    x = 147
    ys = [104, 204, 304, 404]
    parts = [
        text(24, 34, t['mobile_title'], 20, weight=700),
        text(24, 58, t['subtitle_lines'][0], 11.5, C['muted']),
        text(24, 75, t['subtitle_lines'][1], 11.5, C['muted']),
    ]
    for i, y in enumerate(ys):
        parts.append(node(x, y, 126, 54, ['A', 'AB', 'A', 'AC'][i], t['captions'][i]))
    for i, label in enumerate(t['steps']):
        y1 = ys[i] + 56
        y2 = ys[i + 1] - 4
        parts.append(arrow(210, y1, 210, y2))
        parts.append(text(224, (y1 + y2) / 2 + 4, label, 10.8, C['muted'], 'start', 600))
    parts.extend([
        f'<rect x="126" y="466" width="168" height="25" rx="12.5" fill="#f8fafc" stroke="{C["line"]}"/>',
        text(210, 483, t['mobile_redo_note'], 10.2, C['muted'], 'middle', 550, MONO),
        text(210, 520, t['outcomes'], 12.2, C['ink'], 'middle', 650),
        outcome_card(40, 535, 340, 90, 'naive', *t['naive'], compact=True),
        outcome_card(40, 640, 340, 90, 'guarded', *t['guarded'], compact=True),
        text(24, 748, t['mobile_footer'], 10.8, C['muted']),
    ])
    return svg_shell(420, 760, ''.join(parts))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    files = {
        'memento-redo-branch.svg': desktop('en'),
        'memento-redo-branch.es.svg': desktop('es'),
        'memento-redo-branch-mobile.svg': mobile('en'),
        'memento-redo-branch-mobile.es.svg': mobile('es'),
    }
    for name, content in files.items():
        (OUT / name).write_text(content, encoding='utf-8')
        print(name, len(content))


if __name__ == '__main__':
    main()
