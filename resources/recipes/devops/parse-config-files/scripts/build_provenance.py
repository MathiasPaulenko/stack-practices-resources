import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
base = yaml.safe_load((ROOT / "fixtures/config.base.yaml").read_text(encoding="utf-8"))
overlay = yaml.safe_load((ROOT / "fixtures/config.prod.yaml").read_text(encoding="utf-8"))


def flatten(value, prefix=()):
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            out.update(flatten(item, prefix + (key,)))
        return out
    return {prefix: value}


def display(value):
    if isinstance(value, list):
        return "[" + ", ".join(str(x) for x in value) + "]"
    if value is True:
        return "true"
    if value is False:
        return "false"
    return str(value)


base_flat = flatten(base)
overlay_flat = flatten(overlay)
paths = sorted(set(base_flat) | set(overlay_flat), key=lambda p: (p[0] == "database", p))
rows = []
for path in paths:
    base_value = base_flat.get(path)
    overlay_value = overlay_flat.get(path)
    if isinstance(base_value, str) and base_value.startswith("${"):
        source = "environment"
        final = "<redacted>"
    elif path in overlay_flat:
        source = "prod overlay"
        final = overlay_value
    else:
        source = "base"
        final = base_value
    rows.append({
        "path": ".".join(path),
        "base": display(base_value) if path in base_flat else "—",
        "overlay": display(overlay_value) if path in overlay_flat else "—",
        "final": display(final),
        "source": source,
    })

(RESULTS / "config-merge-trace.json").write_text(json.dumps({
    "fixtures": ["config.base.yaml", "config.prod.yaml"],
    "rows": rows,
}, indent=2), encoding="utf-8")

colors = {"base": "#175cd3", "prod overlay": "#16803c", "environment": "#6941c6"}
labels = {
    "en": {
        "title": "Where the effective config comes from",
        "subtitle": "Generated from config.base.yaml + config.prod.yaml · password value redacted",
        "field": "field", "base": "base", "prod": "prod overlay", "final": "final", "source": "source",
        "mobile_note": "base → prod overlay → environment substitution",
    },
    "es": {
        "title": "De dónde sale la configuración efectiva",
        "subtitle": "Generado desde config.base.yaml + config.prod.yaml · password redactada",
        "field": "campo", "base": "base", "prod": "overlay prod", "final": "final", "source": "origen",
        "mobile_note": "base → overlay prod → sustitución de entorno",
    },
}
source_labels = {
    "en": {"base": "base", "prod overlay": "prod", "environment": "env"},
    "es": {"base": "base", "prod overlay": "prod", "environment": "entorno"},
}


def esc(text):
    return str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def desktop(lang):
    t = labels[lang]
    width, height = 900, 520
    cols = [20, 225, 410, 595, 745]
    widths = [195, 175, 175, 140, 135]
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(t["title"])}">',
             '<rect width="100%" height="100%" fill="#fff"/>',
             f'<text x="20" y="30" font-family="Inter,Arial" font-size="20" font-weight="700" fill="#172033">{esc(t["title"])}</text>',
             f'<text x="20" y="52" font-family="Inter,Arial" font-size="12" fill="#5d6b82">{esc(t["subtitle"])}</text>']
    for x, w, key in zip(cols, widths, ["field", "base", "prod", "final", "source"]):
        parts.append(f'<text x="{x}" y="82" font-family="Inter,Arial" font-size="11" font-weight="700" fill="#667085">{esc(t[key])}</text>')
    for i, row in enumerate(rows):
        y = 104 + i * 43
        if i % 2 == 0:
            parts.append(f'<rect x="12" y="{y-20}" width="876" height="36" rx="6" fill="#f8fafc"/>')
        vals = [row["path"], row["base"], row["overlay"], row["final"]]
        for x, w, val in zip(cols, widths, vals):
            text = esc(val if len(str(val)) <= 26 else str(val)[:24] + "…")
            parts.append(f'<text x="{x}" y="{y}" font-family="Inter,Arial" font-size="11" fill="#24314a">{text}</text>')
        color = colors[row["source"]]
        label = source_labels[lang][row["source"]]
        parts.append(f'<rect x="745" y="{y-17}" width="76" height="24" rx="12" fill="{color}" opacity="0.92"/>')
        parts.append(f'<text x="783" y="{y}" text-anchor="middle" font-family="Inter,Arial" font-size="11" font-weight="700" fill="#fff">{label}</text>')
    parts.append('</svg>')
    return "\n".join(parts)


def mobile(lang):
    t = labels[lang]
    width, height = 430, 1000
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{esc(t["title"])}">',
             '<rect width="100%" height="100%" fill="#fff"/>',
             f'<text x="18" y="28" font-family="Inter,Arial" font-size="19" font-weight="700" fill="#172033">{esc(t["title"])}</text>',
             f'<text x="18" y="49" font-family="Inter,Arial" font-size="11" fill="#5d6b82">{esc(t["mobile_note"])}</text>']
    for i, row in enumerate(rows):
        y = 74 + i * 92
        color = colors[row["source"]]
        label = source_labels[lang][row["source"]]
        parts.append(f'<rect x="14" y="{y}" width="402" height="82" rx="8" fill="#f8fafc" stroke="#e4e7ec"/>')
        parts.append(f'<text x="26" y="{y+19}" font-family="Inter,Arial" font-size="12" font-weight="700" fill="#24314a">{esc(row["path"])}</text>')
        if row["source"] == "prod overlay":
            detail = f'base: {row["base"]} → prod: {row["overlay"]}'
        elif row["source"] == "environment":
            detail = f'{row["base"]} → env'
        else:
            detail = f'base: {row["base"]}'
        parts.append(f'<text x="26" y="{y+40}" font-family="Inter,Arial" font-size="10" fill="#667085">{esc(detail)}</text>')
        parts.append(f'<text x="26" y="{y+61}" font-family="Inter,Arial" font-size="11" fill="#475467">final: {esc(row["final"])}</text>')
        parts.append(f'<rect x="326" y="{y+12}" width="76" height="24" rx="12" fill="{color}" opacity="0.92"/>')
        parts.append(f'<text x="364" y="{y+28}" text-anchor="middle" font-family="Inter,Arial" font-size="11" font-weight="700" fill="#fff">{label}</text>')
    parts.append('</svg>')
    return "\n".join(parts)


for lang in ("en", "es"):
    suffix = ".es" if lang == "es" else ""
    (RESULTS / f"config-merge-provenance{suffix}.svg").write_text(desktop(lang), encoding="utf-8")
    (RESULTS / f"config-merge-provenance-mobile{suffix}.svg").write_text(mobile(lang), encoding="utf-8")
print("provenance artifacts written")
