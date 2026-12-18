import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
manifest = json.loads((RESULTS / "runs.json").read_text(encoding="utf-8"))
runs = {item["name"]: item for item in manifest["runs"] if item.get("kind") in {"parse-fixture", "roundtrip"}}

ROWS = [
    ("python-tomllib-tomliw", "Python · tomllib + tomli-w", "Python · tomllib + tomli-w"),
    ("python-tomlkit", "Python · tomlkit", "Python · tomlkit"),
    ("javascript-smol-toml", "JavaScript · smol-toml", "JavaScript · smol-toml"),
    ("java-tomlj-jackson", "Java · tomlj + Jackson", "Java · tomlj + Jackson"),
]
COLS = [
    ("read", "reads valid\nconfig", "lee config\nválida"),
    ("write", "writes\nTOML", "escribe\nTOML"),
    ("position", "error line\n+column", "línea+columna\nde error"),
    ("accumulate", "errors in\none pass", "errores en\nuna pasada"),
    ("comments", "comments survive\nedit", "comentarios sobreviven\na edición"),
    ("bigint", "integer above\n2^53", "entero mayor\nque 2^53"),
]


def prefixed(prefix):
    return {
        "valid": runs[f"{prefix}-parse-valid"],
        "duplicate": runs[f"{prefix}-parse-duplicate-key"],
        "unterminated": runs[f"{prefix}-parse-unterminated"],
        "multi": runs[f"{prefix}-parse-multi-error"],
        "bigint": runs[f"{prefix}-parse-big-int"],
    }


def linecol(item):
    return any(error.get("line") is not None and error.get("column") is not None for error in item.get("errors", []))


def position_value(duplicate, unterminated):
    score = int(linecol(duplicate)) + int(linecol(unterminated))
    if score == 2:
        return "yes"
    if score == 1:
        return "partial"
    return "no"


py = prefixed("python")
tk = prefixed("python-tomlkit")
js = prefixed("node")
jv = prefixed("java")
roundtrips = {
    "python-tomllib-tomliw": runs["python-roundtrip-tomliw"],
    "python-tomlkit": runs["python-roundtrip-tomlkit"],
    "javascript-smol-toml": runs["node-roundtrip-smol-toml"],
    "java-tomlj-jackson": runs["java-roundtrip-jackson"],
}


def bigint_cell(item):
    integer = item.get("integer", {})
    return "exact" if integer.get("status") == "exact" else "rejected"


data = {
    "python-tomllib-tomliw": {
        "read": "yes" if py["valid"]["status"] == "ok" else "no",
        "write": "yes" if roundtrips["python-tomllib-tomliw"]["status"] == "ok" else "no",
        "position": position_value(py["duplicate"], py["unterminated"]),
        "accumulate": str(py["multi"].get("errorCount", 0)),
        "comments": "yes" if roundtrips["python-tomllib-tomliw"].get("commentsPreserved") else "no",
        "bigint": bigint_cell(py["bigint"]),
    },
    "python-tomlkit": {
        "read": "yes" if tk["valid"]["status"] == "ok" else "no",
        "write": "yes" if roundtrips["python-tomlkit"]["status"] == "ok" else "no",
        "position": position_value(tk["duplicate"], tk["unterminated"]),
        "accumulate": str(tk["multi"].get("errorCount", 0)),
        "comments": "yes" if roundtrips["python-tomlkit"].get("commentsPreserved") else "no",
        "bigint": bigint_cell(tk["bigint"]),
    },
    "javascript-smol-toml": {
        "read": "yes" if js["valid"]["status"] == "ok" else "no",
        "write": "yes" if roundtrips["javascript-smol-toml"]["status"] == "ok" else "no",
        "position": position_value(js["duplicate"], js["unterminated"]),
        "accumulate": str(js["multi"].get("errorCount", 0)),
        "comments": "yes" if roundtrips["javascript-smol-toml"].get("commentsPreserved") else "no",
        "bigint": bigint_cell(js["bigint"]),
    },
    "java-tomlj-jackson": {
        "read": "yes" if jv["valid"]["status"] == "ok" else "no",
        "write": "yes" if roundtrips["java-tomlj-jackson"]["status"] == "ok" else "no",
        "position": position_value(jv["duplicate"], jv["unterminated"]),
        "accumulate": str(jv["multi"].get("errorCount", 0)),
        "comments": "yes" if roundtrips["java-tomlj-jackson"].get("commentsPreserved") else "no",
        "bigint": bigint_cell(jv["bigint"]),
    },
}
(RESULTS / "matrix.json").write_text(json.dumps(data, indent=2), encoding="utf-8")

colors = {
    "yes": "#16803c",
    "exact": "#16803c",
    "no": "#b42318",
    "partial": "#b54708",
    "rejected": "#b54708",
    "1": "#175cd3",
    "2": "#175cd3",
}
texts = {
    "yes": ("yes", "sí"),
    "no": ("no", "no"),
    "partial": ("partial", "parcial"),
    "exact": ("exact", "exacto"),
    "rejected": ("rejects", "rechaza"),
    "1": ("1", "1"),
    "2": ("2", "2"),
}
mobile_texts = {
    "rejected": ("reject", "rechaza"),
    "partial": ("part.", "parc."),
    "exact": ("exact", "exacto"),
}


def svg(lang="en", mobile=False):
    es = lang == "es"
    title = "Un TOML, cuatro comportamientos" if es else "Same TOML, four behaviors"
    measured = manifest["methodology"]["measuredAt"]
    subtitle = f"Fixtures compartidos · medido el {measured}" if es else f"Shared fixtures · measured {measured}"
    width, height = (360, 500) if mobile else (900, 360)
    left = 20 if mobile else 205
    top = 98 if mobile else 94
    cw = 54 if mobile else 108
    rh = 88 if mobile else 56
    rect_h = 46 if mobile else 42
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-label="{title}">',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="20" y="28" font-family="Inter,Arial" font-size="20" font-weight="700" fill="#172033">{title}</text>',
        f'<text x="20" y="50" font-family="Inter,Arial" font-size="13" fill="#5d6b82">{subtitle}</text>',
    ]
    mobile_cols = {
        "read": ("read", "lee"),
        "write": ("write", "escribe"),
        "position": ("line/col", "lín/col"),
        "accumulate": ("errors", "errores"),
        "comments": ("comm.", "coment."),
        "bigint": ("int>2^53", "int>2^53"),
    }
    for c, (key, en, eslabel) in enumerate(COLS):
        x = left + c * cw + cw / 2
        if mobile:
            label = mobile_cols[key][1 if es else 0]
            parts.append(f'<text x="{x}" y="82" text-anchor="middle" font-family="Inter,Arial" font-size="12" fill="#44536a">{label}</text>')
        else:
            label = eslabel if es else en
            for j, line in enumerate(label.split("\n")):
                parts.append(f'<text x="{x}" y="{66+j*13}" text-anchor="middle" font-family="Inter,Arial" font-size="12" fill="#44536a">{line}</text>')
    for r, (key, enname, esname) in enumerate(ROWS):
        y = top + r * rh
        name = esname if es else enname
        if mobile:
            parts.append(f'<text x="20" y="{y+13}" font-family="Inter,Arial" font-size="13" font-weight="650" fill="#24314a">{name}</text>')
            cell_y = y + 24
        else:
            parts.append(f'<text x="20" y="{y+27}" font-family="Inter,Arial" font-size="13.5" font-weight="650" fill="#24314a">{name}</text>')
            cell_y = y
        for c, (col, _, _) in enumerate(COLS):
            val = data[key][col]
            x = left + c * cw
            fill = colors[val]
            if mobile and val in mobile_texts:
                text = mobile_texts[val][1 if es else 0]
            else:
                text = texts[val][1 if es else 0]
            font_size = 12.5 if val in {"rejected", "partial"} else 14
            parts.append(f'<rect x="{x+3}" y="{cell_y}" width="{cw-6}" height="{rect_h}" rx="7" fill="{fill}" opacity="0.92"/>')
            parts.append(f'<text x="{x+cw/2}" y="{cell_y+28}" text-anchor="middle" font-family="Inter,Arial" font-size="{font_size}" font-weight="700" fill="#fff">{text}</text>')
    if mobile:
        note_lines = (
            ("“rechaza” es mejor que perder precisión en silencio;", "la fila tomlj+Jackson usa Jackson para escribir.")
            if es
            else ("“rejects” beats silent precision loss;", "the tomlj+Jackson row uses Jackson for writing.")
        )
        for index, line in enumerate(note_lines):
            parts.append(f'<text x="20" y="{height-39+index*22}" font-family="Inter,Arial" font-size="12" fill="#667085">{line}</text>')
        parts.append("</svg>")
    else:
        note = "“rechaza” es mejor que perder precisión en silencio; la fila tomlj+Jackson usa Jackson para escribir." if es else "“rejects” beats silent precision loss; the tomlj+Jackson row uses Jackson for writing."
        parts.append(f'<text x="20" y="{height-18}" font-family="Inter,Arial" font-size="12" fill="#667085">{note}</text></svg>')
    return "\n".join(parts)


for lang in ("en", "es"):
    suffix = ".es" if lang == "es" else ""
    (RESULTS / f"toml-runtime-matrix{suffix}.svg").write_text(svg(lang), encoding="utf-8")
    (RESULTS / f"toml-runtime-matrix-mobile{suffix}.svg").write_text(svg(lang, True), encoding="utf-8")
print("matrix artifacts written")

