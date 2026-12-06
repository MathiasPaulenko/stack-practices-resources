"""Generate localized SVG heatmaps from results.json."""

from __future__ import annotations

import argparse
import html
import json
import textwrap
from pathlib import Path

IMPLEMENTATION_LABELS = {
    "python_reference": ("Python ref", "Python ref"),
    "flatten_dict": ("flatten-dict", "flatten-dict"),
    "javascript_reference": ("JS ref", "JS ref"),
    "flat_js": ("flat", "flat"),
    "java_reference": ("Java ref", "Java ref"),
    "json_flattener": ("json-flattener", "json-flattener"),
}

OUTCOME_LETTERS = {
    "lossless": "L",
    "changed": "C",
    "accepted": "A",
    "error": "E",
    "unsupported": "U",
}

TEXT = {
    "en": {
        "title": "Flatten/unflatten conformance matrix",
        "subtitle": "22 shared corpus cases × 6 implementations. Letters are the observed outcome; color shows whether it matches the strict contract.",
        "case": "Corpus case",
        "expected": "Expected",
        "match": "matches the contract",
        "mismatch": "completed but violates it",
        "error": "error outcome",
        "legend": "L lossless · C changed · A accepted · E error · U unsupported",
        "source": "Source: conformance-corpus.json + results.json · generated {date} · Python {python}, Node {node}, Java {java}",
    },
    "es": {
        "title": "Matriz de conformidad flatten/unflatten",
        "subtitle": "22 casos compartidos × 6 implementaciones. Las letras muestran el resultado observado; el color indica si cumple el contrato estricto.",
        "case": "Caso del corpus",
        "expected": "Esperado",
        "match": "cumple el contrato",
        "mismatch": "termina pero lo incumple",
        "error": "termina con error",
        "legend": "L sin pérdida · C cambiado · A aceptado · E error · U no soportado",
        "source": "Fuente: conformance-corpus.json + results.json · generado {date} · Python {python}, Node {node}, Java {java}",
    },
}

MOBILE_CASE_LABELS = {
    "plain_nested": "plain nested",
    "arrays_of_objects": "arrays of objs",
    "empty_containers": "empty containers",
    "numeric_object_keys": "numeric keys",
    "delimiter_in_key": "dot in key",
    "square_brackets_in_key": "brackets in key",
    "quotes_and_backslash_in_key": "quote/backslash",
    "unicode_keys": "unicode keys",
    "empty_string_key": "empty key",
    "prototype_pollution_keys": "proto keys",
    "root_array": "root array",
    "explicit_null_array": "null array",
    "scalar_leaves": "scalar leaves",
    "deep_nesting_within_limit": "depth 24",
    "depth_limit_exceeded": "depth 33",
    "circular_reference": "circular ref",
    "root_scalar": "root scalar",
    "root_empty_object": "root empty obj",
    "conflict_parent_scalar": "scalar conflict",
    "conflict_container_type": "container conflict",
    "sparse_index_gap": "index gap",
    "nonterminal_nested_value": "nested value",
}


def esc(value: object) -> str:
    return html.escape(str(value), quote=True)


def cell_style(result: dict) -> tuple[str, str]:
    outcome = result["outcome"]
    if result["match"]:
        return "#dcfce7", "#16a34a"
    if outcome == "error":
        return "#fee2e2", "#dc2626"
    return "#fef3c7", "#d97706"


def render(data: dict, lang: str, mobile: bool) -> str:
    text = TEXT[lang]
    implementations = data["implementations"]
    cases = data["cases"]

    if mobile:
        width, left, column_width, top, row_height = 390, 145, 37, 180, 34
        case_font, header_font, body_font = 9.5, 8.8, 10
    else:
        width, left, column_width, top, row_height = 1120, 305, 125, 154, 26
        case_font, header_font, body_font = 13, 11.5, 12

    bottom = 122 if mobile else 108
    height = top + len(cases) * row_height + bottom
    grid_width = len(implementations) * column_width
    generated_date = data["generated_at"][:10]
    runtime = data["runtimes"]
    source = text["source"].format(date=generated_date, python=runtime["python"], node=runtime["node"], java=runtime["java"])

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(text["title"])}</title>',
        f'<desc id="desc">{esc(text["subtitle"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="24" y="34" font-family="Inter,Arial,sans-serif" font-size="20" font-weight="700" fill="#172554">{esc(text["title"])}</text>',
    ]

    if mobile:
        subtitle_lines = textwrap.wrap(text["subtitle"], width=64, break_long_words=False)
        for index, line in enumerate(filter(None, subtitle_lines)):
            parts.append(f'<text x="24" y="{57 + index * 15}" font-family="Inter,Arial,sans-serif" font-size="10.5" fill="#475569">{esc(line)}</text>')
    else:
        parts.append(f'<text x="24" y="60" font-family="Inter,Arial,sans-serif" font-size="13" fill="#475569">{esc(text["subtitle"])}</text>')

    parts.append(f'<text x="24" y="{top - 18}" font-family="Inter,Arial,sans-serif" font-size="{header_font}" font-weight="700" fill="#334155">{esc(text["case"])}</text>')
    if not mobile:
        parts.append(f'<text x="{left - 70}" y="{top - 18}" font-family="Inter,Arial,sans-serif" font-size="{header_font}" font-weight="700" fill="#334155">{esc(text["expected"])}</text>')

    for column, implementation in enumerate(implementations):
        x = left + column * column_width + column_width / 2
        label = IMPLEMENTATION_LABELS[implementation][0]
        if mobile:
            parts.append(
                f'<text x="{x}" y="{top - 12}" transform="rotate(48 {x} {top - 12})" text-anchor="end" '
                f'font-family="Inter,Arial,sans-serif" font-size="{header_font}" font-weight="700" fill="#334155">{esc(label)}</text>'
            )
        else:
            words = label.split()
            if len(words) > 1:
                parts.append(f'<text x="{x}" y="{top - 31}" text-anchor="middle" font-family="Inter,Arial,sans-serif" font-size="{header_font}" font-weight="700" fill="#334155">{esc(words[0])}</text>')
                parts.append(f'<text x="{x}" y="{top - 15}" text-anchor="middle" font-family="Inter,Arial,sans-serif" font-size="{header_font}" font-weight="700" fill="#334155">{esc(" ".join(words[1:]))}</text>')
            else:
                parts.append(f'<text x="{x}" y="{top - 18}" text-anchor="middle" font-family="Inter,Arial,sans-serif" font-size="{header_font}" font-weight="700" fill="#334155">{esc(label)}</text>')

    for row, case in enumerate(cases):
        y = top + row * row_height
        center_y = y + row_height * 0.68
        if row % 2 == 0:
            parts.append(f'<rect x="12" y="{y}" width="{width - 24}" height="{row_height}" rx="4" fill="#f8fafc"/>')
        label = MOBILE_CASE_LABELS.get(case["id"], case["id"].replace("_", " ")) if mobile else case["id"].replace("_", " ")
        expected_letter = OUTCOME_LETTERS[case["expected"]]
        if mobile:
            parts.append(f'<text x="24" y="{y + 14}" font-family="Inter,Arial,sans-serif" font-size="{case_font}" fill="#0f172a">{esc(label)}</text>')
            parts.append(f'<text x="24" y="{y + 28}" font-family="Inter,Arial,sans-serif" font-size="8" fill="#64748b">{esc(text["expected"])} {expected_letter}</text>')
        else:
            parts.append(f'<text x="24" y="{center_y}" font-family="Inter,Arial,sans-serif" font-size="{case_font}" fill="#0f172a">{esc(label)}</text>')
            parts.append(f'<text x="{left - 46}" y="{center_y}" text-anchor="middle" font-family="Inter,Arial,sans-serif" font-size="{body_font}" font-weight="700" fill="#64748b">{expected_letter}</text>')

        for column, implementation in enumerate(implementations):
            result = case["results"][implementation]
            fill, stroke = cell_style(result)
            x = left + column * column_width
            padding = 5 if mobile else 10
            parts.append(f'<rect x="{x + padding}" y="{y + 3}" width="{column_width - padding * 2}" height="{row_height - 6}" rx="5" fill="{fill}" stroke="{stroke}" stroke-width="1"/>')
            letter = OUTCOME_LETTERS[result["outcome"]]
            parts.append(f'<text x="{x + column_width / 2}" y="{center_y}" text-anchor="middle" font-family="Inter,Arial,sans-serif" font-size="{body_font}" font-weight="700" fill="#0f172a">{letter}</text>')

    legend_y = top + len(cases) * row_height + 28
    legend_items = [
        ("#dcfce7", "#16a34a", text["match"]),
        ("#fef3c7", "#d97706", text["mismatch"]),
        ("#fee2e2", "#dc2626", text["error"]),
    ]
    if mobile:
        legend_positions = [(24, legend_y), (176, legend_y), (24, legend_y + 18)]
        for (fill, stroke, label), (x_cursor, y_cursor) in zip(legend_items, legend_positions):
            parts.append(f'<rect x="{x_cursor}" y="{y_cursor - 12}" width="14" height="14" rx="3" fill="{fill}" stroke="{stroke}"/>')
            parts.append(f'<text x="{x_cursor + 20}" y="{y_cursor}" font-family="Inter,Arial,sans-serif" font-size="10" fill="#475569">{esc(label)}</text>')
    else:
        x_cursor = 24
        for fill, stroke, label in legend_items:
            parts.append(f'<rect x="{x_cursor}" y="{legend_y - 12}" width="14" height="14" rx="3" fill="{fill}" stroke="{stroke}"/>')
            parts.append(f'<text x="{x_cursor + 20}" y="{legend_y}" font-family="Inter,Arial,sans-serif" font-size="12" fill="#475569">{esc(label)}</text>')
            x_cursor += 205
    parts.append(f'<text x="24" y="{legend_y + (42 if mobile else 24)}" font-family="Inter,Arial,sans-serif" font-size="{9.5 if mobile else 11.5}" fill="#64748b">{esc(text["legend"])}</text>')

    if mobile:
        source_parts = textwrap.wrap(source, width=68, break_long_words=False)
        for index, line in enumerate(filter(None, source_parts)):
            parts.append(f'<text x="24" y="{legend_y + 68 + index * 13}" font-family="Inter,Arial,sans-serif" font-size="8.5" fill="#64748b">{esc(line)}</text>')
    else:
        parts.append(f'<text x="24" y="{legend_y + 48}" font-family="Inter,Arial,sans-serif" font-size="11" fill="#64748b">{esc(source)}</text>')

    parts.append('</svg>')
    return "\n".join(parts) + "\n"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    base_dir = Path(__file__).parent
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    data = json.loads((base_dir / "results.json").read_text(encoding="utf-8"))

    for lang, suffix in (("en", ""), ("es", ".es")):
        for mobile, mobile_suffix in ((False, ""), (True, "-mobile")):
            name = f"flatten-unflatten-conformance-matrix{mobile_suffix}{suffix}.svg"
            (output_dir / name).write_text(render(data, lang, mobile), encoding="utf-8")
            print(f"wrote {name}")


if __name__ == "__main__":
    main()
