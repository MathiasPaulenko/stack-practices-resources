"""Generate the JWKS overlap timeline SVGs (desktop/mobile, EN/ES).

The figure visualizes the same worked example the article and
`rotation_lab.py jwks-overlap` use: cache TTL 300s, token lifetime 900s,
clock skew 60s, conservative end-to-end overlap 1260s (21 minutes), valid
only because the signer switch is bounded by the publish-ahead window.
"""

import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"

INK = "#172033"
MUTED = "#5d6b82"
FAINT = "#667085"
BLUE = "#175cd3"
AMBER = "#b54708"
GRAY = "#98a2b3"
GREEN = "#16803c"
AXIS = "#d0d5dd"
FONT = "Inter,Arial,sans-serif"

STRINGS = {
    "en": {
        "title": "JWKS overlap on a timeline: why the budget is 21 minutes",
        "subtitle": "cache TTL 300s · token lifetime 900s · clock skew 60s · signer switch bounded by the publish-ahead window",
        "publish_caption": "publish-ahead window",
        "retire_caption": "retirement window — measured from the last possible old-key signature",
        "cache_bar": "cache TTL 300s",
        "token_bar": "old-key tokens expire · lifetime 900s",
        "skew_bar": "skew 60s",
        "events": [
            "t=0 — the new public key is published in the JWKS; no signer uses it yet",
            "t=300 — signer switch: last possible old-key signature, caches have refreshed",
            "t=1200 — the last token signed with the old key expires (300+900)",
            "t=1260 — retirement gate: the old key can leave the JWKS (1200+60 skew)",
        ],
        "note": ["Conservative end-to-end budget: 300+900+60 = 1260s = 21min — valid only because", "the signer switch is bounded by the publish-ahead window."],
        "source": "Source: rotation_lab.py jwks-overlap --cache-ttl 300 --token-lifetime 900 --clock-skew 60 · generated 2026-12-18",
        "seconds": "s",
    },
    "es": {
        "title": "El solapamiento JWKS en una línea temporal: por qué el presupuesto es 21 minutos",
        "subtitle": "TTL de caché 300s · vida de token 900s · skew de reloj 60s · cambio de firmante acotado por la ventana de publicación",
        "publish_caption": "ventana de publicación previa",
        "retire_caption": "ventana de retirada — medida desde la última firma posible con la clave antigua",
        "cache_bar": "TTL de caché 300s",
        "token_bar": "expiran los tokens de la clave antigua · vida 900s",
        "skew_bar": "skew 60s",
        "events": [
            "t=0 — la clave pública nueva se publica en el JWKS; ningún firmante la usa aún",
            "t=300 — cambio de firmante: última firma posible con la clave antigua, cachés ya renovadas",
            "t=1200 — expira el último token firmado con la clave antigua (300+900)",
            "t=1260 — gate de retirada: la clave antigua puede salir del JWKS (1200+60 de skew)",
        ],
        "note": ["Presupuesto conservador extremo a extremo: 300+900+60 = 1260s = 21min — válido solo", "porque el cambio de firmante está acotado por la ventana de publicación previa."],
        "source": "Fuente: rotation_lab.py jwks-overlap --cache-ttl 300 --token-lifetime 900 --clock-skew 60 · generado 2026-12-18",
        "seconds": "s",
    },
}


def esc(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def desktop(lang, cache_ttl, token_lifetime, skew):
    s = STRINGS[lang]
    total = cache_ttl + token_lifetime + skew
    switch = cache_ttl
    expiry = switch + token_lifetime
    width, height = 900, 414
    x0, x1 = 60, 872
    scale = (x1 - x0) / total

    def tx(t):
        return x0 + t * scale

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="20" y="28" font-family="{FONT}" font-size="18" font-weight="700" fill="{INK}">{esc(s["title"])}</text>',
        f'<text x="20" y="49" font-family="{FONT}" font-size="12" fill="{MUTED}">{esc(s["subtitle"])}</text>',
    ]

    bar_h = 26
    row1_y, row2_y = 92, 150

    # Row captions
    parts.append(f'<text x="{x0}" y="{row1_y - 8}" font-family="{FONT}" font-size="12.5" font-weight="650" fill="{INK}">{esc(s["publish_caption"])}</text>')
    parts.append(f'<text x="{tx(switch) + 6}" y="{row2_y - 8}" font-family="{FONT}" font-size="12.5" font-weight="650" fill="{INK}">{esc(s["retire_caption"])}</text>')

    # Publish-ahead bar [0, cache_ttl]
    parts.append(f'<rect x="{tx(0)}" y="{row1_y}" width="{tx(cache_ttl) - tx(0)}" height="{bar_h}" rx="6" fill="{BLUE}" opacity="0.92"/>')
    parts.append(f'<text x="{(tx(0) + tx(cache_ttl)) / 2}" y="{row1_y + 17}" text-anchor="middle" font-family="{FONT}" font-size="12" font-weight="700" fill="#ffffff">{esc(s["cache_bar"])}</text>')

    # Retirement window: token lifetime [switch, expiry] amber + skew [expiry, total] gray
    parts.append(f'<rect x="{tx(switch)}" y="{row2_y}" width="{tx(expiry) - tx(switch)}" height="{bar_h}" rx="6" fill="{AMBER}" opacity="0.92"/>')
    parts.append(f'<rect x="{tx(expiry)}" y="{row2_y}" width="{tx(total) - tx(expiry)}" height="{bar_h}" fill="{GRAY}" opacity="0.95"/>')
    parts.append(f'<text x="{(tx(switch) + tx(expiry)) / 2}" y="{row2_y + 17}" text-anchor="middle" font-family="{FONT}" font-size="12" font-weight="700" fill="#ffffff">{esc(s["token_bar"])}</text>')
    # skew label under the narrow segment with a leader line
    skew_mid = (tx(expiry) + tx(total)) / 2
    parts.append(f'<line x1="{skew_mid}" y1="{row2_y + bar_h}" x2="{skew_mid}" y2="{row2_y + bar_h + 12}" stroke="{FAINT}" stroke-width="1"/>')
    parts.append(f'<text x="{skew_mid}" y="{row2_y + bar_h + 24}" text-anchor="middle" font-family="{FONT}" font-size="11" font-weight="650" fill="{MUTED}">{esc(s["skew_bar"])}</text>')

    # Axis
    axis_y = 214
    parts.append(f'<line x1="{x0}" y1="{axis_y}" x2="{x1}" y2="{axis_y}" stroke="{AXIS}" stroke-width="1.5"/>')
    for t in range(0, total + 1, 300):
        parts.append(f'<line x1="{tx(t)}" y1="{axis_y - 4}" x2="{tx(t)}" y2="{axis_y + 4}" stroke="{AXIS}" stroke-width="1.5"/>')
        parts.append(f'<text x="{tx(t)}" y="{axis_y + 18}" text-anchor="middle" font-family="{FONT}" font-size="11" fill="{FAINT}">{t}{s["seconds"]}</text>')
    parts.append(f'<line x1="{tx(total)}" y1="{axis_y - 4}" x2="{tx(total)}" y2="{axis_y + 4}" stroke="{AXIS}" stroke-width="1.5"/>')
    parts.append(f'<text x="{tx(total)}" y="{axis_y + 18}" text-anchor="middle" font-family="{FONT}" font-size="11" fill="{FAINT}">{total}{s["seconds"]}</text>')

    # Event markers: numbered circles on the axis + legend below
    events_t = [0, switch, expiry, total]
    for i, t in enumerate(events_t, start=1):
        cx = tx(t)
        parts.append(f'<line x1="{cx}" y1="{row1_y - 2}" x2="{cx}" y2="{axis_y}" stroke="{FAINT}" stroke-width="1" stroke-dasharray="3,3" opacity="0.6"/>')
        parts.append(f'<circle cx="{cx}" cy="{axis_y}" r="10" fill="{GREEN}"/>')
        parts.append(f'<text x="{cx}" y="{axis_y + 4}" text-anchor="middle" font-family="{FONT}" font-size="11" font-weight="700" fill="#ffffff">{i}</text>')

    legend_y = 256
    for i, line in enumerate(s["events"], start=1):
        y = legend_y + (i - 1) * 21
        parts.append(f'<circle cx="30" cy="{y - 4}" r="9" fill="{GREEN}"/>')
        parts.append(f'<text x="30" y="{y}" text-anchor="middle" font-family="{FONT}" font-size="10.5" font-weight="700" fill="#ffffff">{i}</text>')
        parts.append(f'<text x="48" y="{y}" font-family="{FONT}" font-size="12.5" fill="{INK}">{esc(line)}</text>')

    note_y = legend_y + 4 * 21 + 8
    for j, line in enumerate(s["note"]):
        parts.append(f'<text x="20" y="{note_y + j * 15}" font-family="{FONT}" font-size="12" font-weight="650" fill="{AMBER}">{esc(line)}</text>')
    parts.append(f'<text x="20" y="{note_y + 38}" font-family="{FONT}" font-size="11" fill="{FAINT}">{esc(s["source"])}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def mobile(lang, cache_ttl, token_lifetime, skew):
    """Vertical redesign for ~360px: time flows top to bottom."""
    s = STRINGS[lang]
    total = cache_ttl + token_lifetime + skew
    switch = cache_ttl
    expiry = switch + token_lifetime
    width, height = 360, 660
    spine_x = 26
    y0, y1 = 128, 452
    scale = (y1 - y0) / total

    def ty(t):
        return y0 + t * scale

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]
    # Title wrapped manually into two lines
    title = s["title"]
    if lang == "en":
        t1, t2 = "JWKS overlap on a timeline:", "why the budget is 21 minutes"
    else:
        t1, t2 = "El solapamiento JWKS en una línea", "temporal: por qué son 21 minutos"
    parts.append(f'<text x="14" y="24" font-family="{FONT}" font-size="15" font-weight="700" fill="{INK}">{esc(t1)}</text>')
    parts.append(f'<text x="14" y="43" font-family="{FONT}" font-size="15" font-weight="700" fill="{INK}">{esc(t2)}</text>')
    if lang == "en":
        sub1, sub2 = "cache TTL 300s · token lifetime 900s · skew 60s", "signer switch bounded by the publish-ahead window"
    else:
        sub1, sub2 = "TTL de caché 300s · vida de token 900s · skew 60s", "cambio de firmante acotado por la publicación previa"
    parts.append(f'<text x="14" y="63" font-family="{FONT}" font-size="10.5" fill="{MUTED}">{esc(sub1)}</text>')
    parts.append(f'<text x="14" y="78" font-family="{FONT}" font-size="10.5" fill="{MUTED}">{esc(sub2)}</text>')

    bar_w = 20
    bar_x = spine_x + 8

    # Vertical window bars
    parts.append(f'<rect x="{bar_x}" y="{ty(0)}" width="{bar_w}" height="{ty(cache_ttl) - ty(0)}" rx="5" fill="{BLUE}" opacity="0.92"/>')
    parts.append(f'<rect x="{bar_x}" y="{ty(switch)}" width="{bar_w}" height="{ty(expiry) - ty(switch)}" rx="5" fill="{AMBER}" opacity="0.92"/>')
    parts.append(f'<rect x="{bar_x}" y="{ty(expiry)}" width="{bar_w}" height="{ty(total) - ty(expiry)}" fill="{GRAY}" opacity="0.95"/>')

    # Bar labels to the right, horizontally
    lx = bar_x + bar_w + 10
    mid_cache = (ty(0) + ty(cache_ttl)) / 2
    mid_token = (ty(switch) + ty(expiry)) / 2
    mid_skew = (ty(expiry) + ty(total)) / 2
    if lang == "en":
        cache_lines = ["publish-ahead window", "cache TTL 300s"]
        token_lines = ["retirement window", "old-key tokens expire", "lifetime 900s"]
    else:
        cache_lines = ["publicación previa", "TTL de caché 300s"]
        token_lines = ["ventana de retirada", "expiran los tokens de la", "clave antigua · vida 900s"]
    for j, line in enumerate(cache_lines):
        weight = "700" if j == 0 else "400"
        fill = INK if j == 0 else MUTED
        parts.append(f'<text x="{lx}" y="{mid_cache - 4 + j * 13}" font-family="{FONT}" font-size="11" font-weight="{weight}" fill="{fill}">{esc(line)}</text>')
    for j, line in enumerate(token_lines):
        weight = "700" if j == 0 else "400"
        fill = INK if j == 0 else MUTED
        parts.append(f'<text x="{lx}" y="{mid_token - 10 + j * 13}" font-family="{FONT}" font-size="11" font-weight="{weight}" fill="{fill}">{esc(line)}</text>')
    parts.append(f'<text x="{lx}" y="{mid_skew + 4}" font-family="{FONT}" font-size="11" font-weight="650" fill="{MUTED}">{esc(s["skew_bar"])}</text>')

    # Spine with ticks and numbered event circles
    parts.append(f'<line x1="{spine_x}" y1="{y0}" x2="{spine_x}" y2="{y1}" stroke="{AXIS}" stroke-width="1.5"/>')
    events_t = [0, switch, expiry, total]
    for i, t in enumerate(events_t, start=1):
        cy = ty(t)
        parts.append(f'<circle cx="{spine_x}" cy="{cy}" r="10" fill="{GREEN}"/>')
        parts.append(f'<text x="{spine_x}" y="{cy + 4}" text-anchor="middle" font-family="{FONT}" font-size="11" font-weight="700" fill="#ffffff">{i}</text>')

    # Legend at the bottom — wrapped lines
    legend = {
        "en": [
            ["t=0 — new public key published in the JWKS;", "no signer uses it yet"],
            ["t=300 — signer switch: last possible old-key", "signature; caches have refreshed"],
            ["t=1200 — last old-key token expires (300+900)"],
            ["t=1260 — retirement gate: old key can leave", "the JWKS (1200+60 skew)"],
        ],
        "es": [
            ["t=0 — la clave nueva se publica en el JWKS;", "ningún firmante la usa aún"],
            ["t=300 — cambio de firmante: última firma posible", "con la clave antigua; cachés renovadas"],
            ["t=1200 — expira el último token firmado", "con la clave antigua (300+900)"],
            ["t=1260 — gate de retirada: la clave antigua", "puede salir del JWKS (1200+60 de skew)"],
        ],
    }[lang]
    ly = 480
    for i, lines in enumerate(legend, start=1):
        parts.append(f'<circle cx="22" cy="{ly - 4}" r="8" fill="{GREEN}"/>')
        parts.append(f'<text x="22" y="{ly}" text-anchor="middle" font-family="{FONT}" font-size="10" font-weight="700" fill="#ffffff">{i}</text>')
        for j, line in enumerate(lines):
            parts.append(f'<text x="38" y="{ly + j * 12}" font-family="{FONT}" font-size="10.5" fill="{INK}">{esc(line)}</text>')
        ly += 12 * len(lines) + 8

    # Note + source, wrapped
    if lang == "en":
        note_lines = ["Budget: 300+900+60 = 1260s = 21min — valid only because", "the signer switch is bounded by the publish-ahead window."]
    else:
        note_lines = ["Presupuesto: 300+900+60 = 1260s = 21min — válido solo", "porque el cambio de firmante acota la publicación previa."]
    for j, line in enumerate(note_lines):
        parts.append(f'<text x="14" y="{ly + 6 + j * 12}" font-family="{FONT}" font-size="10" font-weight="650" fill="{AMBER}">{esc(line)}</text>')
    if lang == "en":
        src_lines = ["Source: rotation_lab.py jwks-overlap --cache-ttl 300", "--token-lifetime 900 --clock-skew 60 · generated 2026-12-18"]
    else:
        src_lines = ["Fuente: rotation_lab.py jwks-overlap --cache-ttl 300", "--token-lifetime 900 --clock-skew 60 · generado 2026-12-18"]
    for j, line in enumerate(src_lines):
        parts.append(f'<text x="14" y="{ly + 34 + j * 12}" font-family="{FONT}" font-size="9.5" fill="{FAINT}">{esc(line)}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-ttl", type=int, default=300)
    parser.add_argument("--token-lifetime", type=int, default=900)
    parser.add_argument("--clock-skew", type=int, default=60)
    args = parser.parse_args()

    OUT.mkdir(exist_ok=True)
    outputs = {
        "jwks-overlap-timeline.svg": desktop("en", args.cache_ttl, args.token_lifetime, args.clock_skew),
        "jwks-overlap-timeline.es.svg": desktop("es", args.cache_ttl, args.token_lifetime, args.clock_skew),
        "jwks-overlap-timeline-mobile.svg": mobile("en", args.cache_ttl, args.token_lifetime, args.clock_skew),
        "jwks-overlap-timeline-mobile.es.svg": mobile("es", args.cache_ttl, args.token_lifetime, args.clock_skew),
    }
    for name, svg in outputs.items():
        (OUT / name).write_text(svg, encoding="utf-8")
        print(f"wrote results/{name}")


if __name__ == "__main__":
    main()
