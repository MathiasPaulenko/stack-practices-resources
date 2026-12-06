"""Build the compatibility matrix JSON and SVG assets from measured results."""
import csv
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"


def load_inputs():
    renderer = json.loads((RESULTS / "renderer-smoke.json").read_text(encoding="utf-8"))["rows"]
    linter = json.loads((RESULTS / "linter-matrix.json").read_text(encoding="utf-8"))["rows"]
    with (RESULTS / "generator-matrix.csv").open(encoding="utf-8") as fh:
        generator = list(csv.DictReader(fh))
    return renderer, linter, generator


def status_for(rows, tool, spec):
    row = next(row for row in rows if row["spec"].replace('.yaml','') in (spec, spec.replace('openapi-','')) or row.get("spec") == spec + '.yaml')
    return row["status"]


def build_rows(renderer, linter, generator):
    rows = []
    for tool, label in [("redocly", "Redocly CLI 2.87.0 lint"), ("spectral", "Spectral 6.17.1 lint")]:
        subset = [row for row in linter if row["tool"] == tool]
        rows.append({"tool": label, "layer": "lint", "results": {row["spec"].replace("openapi-", "").replace(".yaml", ""): row["status"] for row in subset}, "note": "exit 0 with pinned ruleset"})
    for tool, label in [("swagger-ui", "Swagger UI 5.36.0 render"), ("redoc", "Redoc 3.3.0 render"), ("scalar", "Scalar 1.87.0 render")]:
        subset = [row for row in renderer if row["tool"] == tool]
        rows.append({"tool": label, "layer": "render", "results": {row["spec"].replace("openapi-", "").replace(".yaml", ""): row["status"] for row in subset}, "note": "headless Chrome smoke test; Redoc 3.2 needed one expanding click"})
    for gen, label in [("typescript-axios", "openapi-generator 7.28.0 TypeScript"), ("python", "openapi-generator 7.28.0 Python"), ("java", "openapi-generator 7.28.0 Java")]:
        subset = [row for row in generator if row["generator"] == gen]
        results = {}
        for row in subset:
            version = row["spec"].replace("openapi-", "")
            status = row["status"]
            if version == "3.1" and status == "pass":
                status = "partial"
            results[version] = status
        rows.append({"tool": label, "layer": "codegen", "results": results, "note": "3.1 exits 0 but logs beta support warning"})
    return rows


def write_json(rows):
    payload = {
        "generatedAt": str(date.today()),
        "fixture": "Book Catalog API with auth, RFC 7807 errors, pagination, binary files, polymorphism, deprecation and nullable fields; 3.2 adds nested tags, QUERY and SSE itemSchema.",
        "columns": ["3.0", "3.1", "3.2"],
        "rows": rows,
    }
    (RESULTS / "compatibility-matrix.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload


def mobile_label(tool, layer):
    parts = tool.split(" ", 2)
    if tool.startswith("openapi-generator"):
        versioned, variant = tool.rsplit(" ", 1)
        version = versioned.split(" ")[1]
        return f"{variant} client", f"generator {version} · {layer}"
    name = parts[0] if not tool.startswith(("Redocly", "Swagger")) else " ".join(parts[:2])
    rest = tool[len(name):].strip()
    return name, rest if rest else layer


def esc(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def svg(rows, mobile=False, lang="en"):
    columns = ["3.0", "3.1", "3.2"]
    colors = {"pass": "#2e8b57", "partial": "#c88900", "fail": "#c54242"}
    labels = {"en": {"title": "OpenAPI version support observed in the fixture lab", "mtitle": "OpenAPI version support in the fixture lab", "date": "Measured 2026-12-06 · pinned versions", "pass": "pass", "partial": "partial", "fail": "fail"}, "es": {"title": "Soporte observado por versión de OpenAPI en el laboratorio", "mtitle": "Soporte medido por versión de OpenAPI", "date": "Medido el 2026-12-06 · versiones pineadas", "pass": "pasa", "partial": "parcial", "fail": "falla"}}[lang]
    if mobile:
        width, row_h, left, top = 390, 68, 10, 78
        col_w = 82
        label_w = 134
    else:
        width, row_h, left, top = 1040, 58, 22, 88
        col_w = 145
        label_w = 560
    height = top + row_h * len(rows) + 34
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img">', '<style>text{font-family:Inter,Arial,sans-serif;fill:#172033}.tool{font-size:15px}.head{font-size:13px;font-weight:700;fill:#fff}.small{font-size:11px;fill:#526078}.cell{font-size:12px;font-weight:700;fill:#fff}.row{fill:#f8fafc;stroke:#d9e2ec}.alt{fill:#eef3f8}</style>']
    title = labels["mtitle"] if mobile else labels["title"]
    title_size = 16 if mobile else 20
    out.append(f'<text x="{left}" y="28" style="font-size:{title_size}px;font-weight:700">{esc(title)}</text>')
    out.append(f'<text x="{left}" y="50" class="small">{esc(labels["date"])}</text>')
    x0 = left + label_w
    out.append(f'<rect x="{left}" y="{top-28}" width="{label_w}" height="28" fill="#23324a"/><text x="{left+10}" y="{top-9}" class="head">Tool</text>')
    for i, col in enumerate(columns):
        head = col if mobile else f"OpenAPI {col}"
        hx = x0 + i * col_w + (col_w/2 if mobile else 38)
        anchor = ' text-anchor="middle"' if mobile else ''
        out.append(f'<rect x="{x0+i*col_w}" y="{top-28}" width="{col_w}" height="28" fill="#23324a"/><text x="{hx}" y="{top-9}"{anchor} class="head">{head}</text>')
    for r, row in enumerate(rows):
        y = top + r * row_h
        cls = "row alt" if r % 2 else "row"
        out.append(f'<rect class="{cls}" x="{left}" y="{y}" width="{label_w+3*col_w}" height="{row_h}"/>')
        if mobile:
            name, sub = mobile_label(row["tool"], row["layer"])
        else:
            name, sub = row["tool"], row["layer"]
            if len(name) > 82:
                name = name[:79] + "…"
        out.append(f'<text x="{left+10}" y="{y+23}" class="tool">{esc(name)}</text>')
        out.append(f'<text x="{left+10}" y="{y+41}" class="small">{esc(sub)}</text>')
        for i, col in enumerate(columns):
            status = row["results"][col]
            cx = x0 + i * col_w + col_w/2
            out.append(f'<rect x="{x0+i*col_w+18}" y="{y+12}" width="{col_w-36}" height="34" rx="7" fill="{colors[status]}"/>')
            out.append(f'<text x="{cx}" y="{y+34}" text-anchor="middle" class="cell">{esc(labels[status])}</text>')
    out.append('</svg>')
    return ''.join(out)


def main():
    rows = build_rows(*load_inputs())
    payload = write_json(rows)
    for lang in ("en", "es"):
        suffix = "" if lang == "en" else ".es"
        (RESULTS / f"openapi-version-toolchain-matrix{suffix}.svg").write_text(svg(rows, False, lang), encoding="utf-8")
        (RESULTS / f"openapi-version-toolchain-matrix-mobile{suffix}.svg").write_text(svg(rows, True, lang), encoding="utf-8")
    print("wrote matrix json and svg assets")


if __name__ == "__main__":
    main()
