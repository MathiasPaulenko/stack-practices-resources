import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
runs = json.loads((RESULTS / "runs.json").read_text(encoding="utf-8"))["runs"]

ROWS = [
    ("python-lax", "Python · Pydantic lax", "Python · Pydantic lax"),
    ("python-strict", "Python · Pydantic strict", "Python · Pydantic strict"),
    ("node", "JavaScript · Zod strict", "JavaScript · Zod strict"),
    ("java", "Java · Jackson + Jakarta", "Java · Jackson + Jakarta"),
    ("go", "Go · yaml.v3 KnownFields", "Go · yaml.v3 KnownFields"),
]
COLS = [
    ("missing", "missing\nrequired", "campo\nrequerido"),
    ("unknown", "unknown\nkeys", "claves\ndesconocidas"),
    ("port", "quoted\ninteger", "entero entre\ncomillas"),
    ("bool", "string\nboolean", "booleano entre\ncomillas"),
    ("errors", "semantic errors\naccumulated", "errores semánticos\nacumulados"),
    ("linecol", "line/column\nin machine errors", "línea/columna\nen errores"),
]


VALIDATORS = {
    "python-lax": "python-pydantic-lax",
    "python-strict": "python-pydantic-strict",
    "node": "javascript-zod-strict",
    "java": "java-jackson-jakarta",
    "go": "go-yaml-v3-strict",
}


def find(prefix, fixture):
    expected = VALIDATORS[prefix]
    name = Path(fixture).name
    for item in runs:
        if item.get("validator") == expected and item.get("fixture") == name:
            return item
    raise KeyError((prefix, fixture))


def cell(prefix):
    broken = find(prefix, "config.broken.yaml")
    unknown = find(prefix, "probe.unknown.yaml")
    semantic = find(prefix, "probe.semantic.yaml")
    def has(item, text):
        blob = json.dumps(item).lower()
        return text in blob
    missing = "yes" if has(semantic, "database.username") else "no"
    unk = "yes" if unknown["status"] in {"invalid", "parse-error"} else "no"
    port = "yes" if has(broken, "database.port") or "str `5432` into int" in json.dumps(broken) else "no"
    boolean = "yes" if has(broken, "debug") or "str `false` into bool" in json.dumps(broken) else "no"
    count = str(len(semantic.get("errors", []))) if semantic["status"] == "invalid" else "0"
    parse_blob = json.dumps(unknown) + json.dumps(broken)
    linecol = "partial" if ("line:" in parse_blob or "line " in parse_blob) else "no"
    return {"missing": missing, "unknown": unk, "port": port, "bool": boolean, "errors": count, "linecol": linecol}

data = {key: cell(key) for key, _, _ in ROWS}
(RESULTS / "matrix.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

colors = {"yes": "#16803c", "no": "#b42318", "partial": "#b54708"}
labels = {"yes": ("yes", "sí"), "no": ("no", "no"), "partial": ("partial", "parcial")}

def svg(lang="en", mobile=False):
    es = lang == "es"
    title = "Qué atrapa cada validador" if es else "What each validator catches"
    subtitle = "Fixtures YAML compartidas · medido el 2026-12-08" if es else "Shared YAML fixtures · measured 2026-12-08"
    width, height = (430, 610) if mobile else (820, 390)
    left = 168 if not mobile else 20
    top = 92 if not mobile else 100
    cw = 96 if not mobile else 64
    rh = 54 if not mobile else 92
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{title}">',
             '<rect width="100%" height="100%" fill="#ffffff"/>',
             f'<text x="20" y="28" font-family="Inter,Arial" font-size="20" font-weight="700" fill="#172033">{title}</text>',
             f'<text x="20" y="50" font-family="Inter,Arial" font-size="12" fill="#5d6b82">{subtitle}</text>']
    mobile_cols = {
        "missing": ("missing", "ausente"),
        "unknown": ("unknown", "desconoc."),
        "port": ("quoted int", "entero"),
        "bool": ("quoted bool", "booleano"),
        "errors": ("errors", "errores"),
        "linecol": ("line/col", "línea/col"),
    }
    for c, (key, en, eslabel) in enumerate(COLS):
        x = left + c * cw + cw / 2
        if mobile:
            label = mobile_cols[key][1 if es else 0]
            parts.append(f'<text x="{x}" y="76" text-anchor="middle" font-family="Inter,Arial" font-size="10" fill="#44536a">{label}</text>')
        else:
            label = eslabel if es else en
            for j, line in enumerate(label.split("\n")):
                parts.append(f'<text x="{x}" y="{70+j*11}" text-anchor="middle" font-family="Inter,Arial" font-size="10" fill="#44536a">{line}</text>')
    for r, (key, enname, esname) in enumerate(ROWS):
        y = top + r * rh
        name = esname if es else enname
        cell_y = y + 28 if mobile else y
        label_y = y + 16 if mobile else y + 29
        rect_height = 48 if mobile else 42
        text_offset = 30 if mobile else 26
        parts.append(f'<text x="20" y="{label_y}" font-family="Inter,Arial" font-size="12" font-weight="600" fill="#24314a">{name}</text>')
        for c, (col, _, _) in enumerate(COLS):
            val = data[key][col]
            x = left + c * cw
            if col == "errors":
                fill, text = "#175cd3", val
            else:
                fill = colors[val]
                text = labels[val][1 if es else 0]
            parts.append(f'<rect x="{x+4}" y="{cell_y}" width="{cw-8}" height="{rect_height}" rx="7" fill="{fill}" opacity="0.92"/>')
            parts.append(f'<text x="{x+cw/2}" y="{cell_y+text_offset}" text-anchor="middle" font-family="Inter,Arial" font-size="12" font-weight="700" fill="#fff">{text}</text>')
    note = "“parcial” = línea/columna en binding YAML, no en violaciones de schema." if es else "“partial” = line/column in YAML binding errors, not schema violations."
    parts.append(f'<text x="20" y="{height-18}" font-family="Inter,Arial" font-size="11" fill="#667085">{note}</text></svg>')
    return "\n".join(parts)

for lang in ("en", "es"):
    suffix = ".es" if lang == "es" else ""
    (RESULTS / f"config-validation-matrix{suffix}.svg").write_text(svg(lang), encoding="utf-8")
    (RESULTS / f"config-validation-matrix-mobile{suffix}.svg").write_text(svg(lang, True), encoding="utf-8")
print("matrix artifacts written")
