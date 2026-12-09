#!/usr/bin/env python3
"""Generate the article evidence SVGs from the real dataset and linter output."""

from __future__ import annotations

import argparse
import csv
import html
from pathlib import Path

FIELDS = [
    ("has_repro_steps", "Reproduction artifact", "Artefacto de reproducción", "Repro"),
    ("has_expected_actual", "Expected vs actual separated", "Esperado vs actual separados", "Esperado/actual"),
    ("has_environment", "Environment details", "Detalles del entorno", "Entorno"),
    ("has_version", "Version or build", "Versión o build", "Versión"),
    ("has_evidence", "Evidence included", "Evidencia incluida", "Evidencia"),
    ("has_frequency", "Frequency stated", "Frecuencia indicada", "Frecuencia"),
    ("has_workaround", "Workaround stated", "Workaround indicado", "Workaround"),
    ("has_regression_boundary", "Regression boundary", "Límite de regresión", "Regresión"),
]

MOBILE_LABELS = {
    "en": {
        "has_repro_steps": "Repro",
        "has_expected_actual": "Expected/actual",
        "has_environment": "Environment",
        "has_version": "Version",
        "has_evidence": "Evidence",
        "has_frequency": "Frequency",
        "has_workaround": "Workaround",
        "has_regression_boundary": "Regression",
    },
    "es": {
        "has_repro_steps": "Repro",
        "has_expected_actual": "Esperado/actual",
        "has_environment": "Entorno",
        "has_version": "Versión",
        "has_evidence": "Evidencia",
        "has_frequency": "Frecuencia",
        "has_workaround": "Workaround",
        "has_regression_boundary": "Regresión",
    },
}

TEXT = {
    "en": {
        "title": "What 72 public bug reports actually contained",
        "title_mobile": ["What 72 public bug reports", "actually contained"],
        "subtitle": "Recent GitHub issues from VS Code, TypeScript, ESLint, Deno, and Ruff. Grouped by whether the repository labeled the report needs-info. Field detection is heuristic; extracted 2026-12-09.",
        "subtitle_mobile": ["Recent GitHub issues from five OSS repos.", "Grouped by repository needs-info labels.", "Field detection is heuristic; extracted 2026-12-09."],
        "general": "Comparison reports (50)",
        "needs": "Labeled needs-info (22)",
        "note": "Code and output are common. Frequency, workaround, and regression boundaries are the rare fields.",
        "note_mobile": ["Code and output are common.", "Frequency, workaround, and regression boundaries are rare."],
        "source": "Source: public-bug-reports.csv in the companion repository",
    },
    "es": {
        "title": "Lo que contenían de verdad 72 reportes públicos",
        "title_mobile": ["Lo que contenían de verdad", "72 reportes públicos"],
        "subtitle": "Issues recientes de VS Code, TypeScript, ESLint, Deno y Ruff. Agrupados según si el repositorio los marcó como needs-info. La detección de campos es heurística; extracción: 2026-12-09.",
        "subtitle_mobile": ["Issues recientes de cinco repos OSS.", "Agrupados por etiquetas needs-info del repo.", "Detección heurística; extracción: 2026-12-09."],
        "general": "Reportes de comparación (50)",
        "needs": "Marcados needs-info (22)",
        "note": "El código y la salida son comunes. Frecuencia, workaround y límite de regresión son los campos raros.",
        "note_mobile": ["El código y la salida son comunes.", "Frecuencia, workaround y regresión son raros."],
        "source": "Fuente: public-bug-reports.csv en el repositorio companion",
    },
}


def esc(text: object) -> str:
    return html.escape(str(text), quote=True)


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def rates(rows: list[dict[str, str]], cohort: str) -> dict[str, float]:
    subset = [row for row in rows if row["cohort"] == cohort]
    return {key: sum(row[key] == "True" for row in subset) / len(subset) for key, *_ in FIELDS}


def svg_text(x: float, y: float, text: str, size: int, fill: str, weight: int = 400, family: str = "Inter,Arial,sans-serif") -> str:
    return f'<text x="{x:.1f}" y="{y:.1f}" font-family="{family}" font-size="{size}" font-weight="{weight}" fill="{fill}">{esc(text)}</text>'


def coverage_svg(rows: list[dict[str, str]], lang: str, mobile: bool) -> str:
    general = rates(rows, "general")
    needs = rates(rows, "needs-info")
    t = TEXT[lang]

    if mobile:
        width, height = 390, 760
        left, max_bar, row_gap = 116, 190, 72
        bar_h, gap_h = 13, 4
        title_size, subtitle_size, label_size = 18, 10, 10
    else:
        width, height = 1120, 660
        left, max_bar, row_gap = 286, 610, 58
        bar_h, gap_h = 17, 5
        title_size, subtitle_size, label_size = 20, 13, 13

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{esc(t["title"])}</title>',
        f'<desc id="desc">{esc(t["subtitle"])}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
    ]

    if mobile:
        for line_index, line in enumerate(t["title_mobile"]):
            parts.append(svg_text(24, 30 + line_index * 18, line, title_size, "#172554", 700))
        for line_index, line in enumerate(t["subtitle_mobile"]):
            parts.append(svg_text(24, 66 + line_index * 14, line, subtitle_size, "#475569"))
    else:
        parts.append(svg_text(24, 34, t["title"], title_size, "#172554", 700))
        parts.append(svg_text(24, 58, t["subtitle"], subtitle_size, "#475569"))

    legend_y = 112 if mobile else 86
    parts.extend(
        [
            f'<rect x="24" y="{legend_y - 11}" width="12" height="12" rx="2" fill="#2563eb"/>',
            svg_text(42, legend_y, t["general"], 11 if mobile else 12, "#334155", 600),
            f'<rect x="{220 if mobile else 238}" y="{legend_y - 11}" width="12" height="12" rx="2" fill="#d97706"/>',
            svg_text((238 if mobile else 256), legend_y, t["needs"], 11 if mobile else 12, "#334155", 600),
        ]
    )

    start_y = 148 if mobile else 124
    for index, (key, en_label, es_label, _short_label) in enumerate(FIELDS):
        y = start_y + index * row_gap
        label = MOBILE_LABELS[lang][key] if mobile else (en_label if lang == "en" else es_label)
        if index % 2 == 0:
            parts.append(f'<rect x="10" y="{y - 24}" width="{width - 20}" height="{row_gap - 8}" rx="5" fill="#f8fafc"/>')
        parts.append(svg_text(24, y, label, label_size, "#0f172a", 600))
        for offset, color, value in [(0, "#2563eb", general[key]), (bar_h + gap_h, "#d97706", needs[key])]:
            bar_y = y + 7 + offset
            bar_width = max(2, value * max_bar)
            pct = round(value * 100)
            parts.append(f'<rect x="{left}" y="{bar_y}" width="{bar_width:.1f}" height="{bar_h}" rx="3" fill="{color}"/>')
            parts.append(svg_text(left + bar_width + 8, bar_y + bar_h - 2, f"{pct}%", 10 if mobile else 11, "#334155", 700))

    footer_y = height - 48
    note = t["note"]
    source = t["source"]
    if mobile:
        for line_index, line in enumerate(t["note_mobile"]):
            parts.append(svg_text(24, footer_y + line_index * 16, line, 10, "#475569"))
        parts.append(svg_text(24, height - 14, source, 9, "#64748b"))
    else:
        parts.append(svg_text(24, footer_y, note, 12, "#475569", 600))
        parts.append(svg_text(24, height - 14, source, 11, "#64748b"))
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def interesting_lines(path: Path, wanted: int) -> list[str]:
    lines = path.read_text(encoding="utf-8").splitlines()
    if len(lines) <= wanted:
        return lines
    first = lines[:2]
    missing = [line for line in lines if line.startswith("- missing:")][:7]
    warning = [line for line in lines if "possible credential" in line]
    exit_line = [line for line in lines if line.startswith("exit code")]
    combined = first + missing + warning + exit_line
    deduped: list[str] = []
    for line in combined:
        if line not in deduped:
            deduped.append(line)
    return deduped


def terminal_rows(base: Path, mobile: bool) -> list[tuple[str, str]]:
    blank = interesting_lines(base / "lint-output.blank-template.txt", 12)
    good = interesting_lines(base / "lint-output.good.txt", 12)
    bad = interesting_lines(base / "lint-output.bad.txt", 12)

    if mobile:
        return [
            ("$ python lint-bug-report.py bug-report-template.md", "cmd"),
            (blank[0], "err"),
            (blank[1], "out"),
            ("…", "muted"),
            ("- missing: placeholders are replaced", "err"),
            ("exit code 1", "err"),
            ("", "out"),
            ("$ python lint-bug-report.py examples/bad-report.md", "cmd"),
            (bad[0], "err"),
            ("- missing: summary is specific", "err"),
            ("…", "muted"),
            ("- missing: placeholders are replaced", "err"),
            ("- possible credential, token, cookie,", "err"),
            ("  or private key material detected", "err"),
            ("exit code 1", "err"),
            ("", "out"),
            ("$ python lint-bug-report.py examples/good-report.md", "cmd"),
            (good[0], "ok"),
            (good[1], "out"),
            ("…", "muted"),
            ("- ok: placeholders are replaced", "out"),
            ("exit code 0", "ok"),
        ]

    rows: list[tuple[str, str]] = [("$ python lint-bug-report.py bug-report-template.md", "cmd")]
    rows.extend((line, "err" if line.startswith(("FAIL", "- missing", "- possible", "exit code 1")) else "out") for line in blank)
    rows.append(("", "out"))
    rows.append(("$ python lint-bug-report.py examples/bad-report.md", "cmd"))
    rows.extend((line, "err" if line.startswith(("FAIL", "- missing", "- possible", "exit code 1")) else "out") for line in bad[:11])
    rows.append(("", "out"))
    rows.append(("$ python lint-bug-report.py examples/good-report.md", "cmd"))
    rows.extend((line, "ok" if line.startswith(("PASS", "exit code 0")) else "out") for line in good[:3] + good[-1:])
    return rows


def terminal_svg(base: Path, mobile: bool = False) -> str:
    rows = terminal_rows(base, mobile)
    width = 390 if mobile else 1180
    row_height = 18 if mobile else 24
    font_size = 10 if mobile else 15
    x = 20 if mobile else 34
    first_y = 62 if mobile else 72
    height = first_y + len(rows) * row_height + (18 if mobile else 28)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Bug report linter output excerpt</title>',
        '<desc id="desc">Selected terminal output showing the blank template failing on placeholders, the bad fixture failing with missing evidence and possible credentials, and the good fixture passing.</desc>',
        '<rect width="100%" height="100%" fill="#0f172a"/>',
        f'<rect x="0" y="0" width="100%" height="42" fill="#1e293b"/>',
        '<circle cx="24" cy="21" r="6" fill="#ef4444"/><circle cx="46" cy="21" r="6" fill="#f59e0b"/><circle cx="68" cy="21" r="6" fill="#22c55e"/>',
        svg_text(96, 27, "bug-report-template", 12 if mobile else 15, "#cbd5e1", 400, "Consolas,monospace"),
    ]
    colors = {"cmd": "#93c5fd", "out": "#cbd5e1", "err": "#f87171", "ok": "#4ade80", "muted": "#64748b"}
    y = first_y
    for line, kind in rows:
        limit = 58 if mobile else 118
        display = line if len(line) <= limit else line[: limit - 3] + "..."
        parts.append(svg_text(x, y, display, font_size, colors[kind], 400, "Consolas,monospace"))
        y += row_height
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate bug-report evidence SVGs.")
    parser.add_argument("--dataset", type=Path, default=Path("dataset/public-bug-reports.csv"))
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()

    rows = read_rows(args.dataset)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for lang in ["en", "es"]:
        suffix = "" if lang == "en" else ".es"
        (args.output_dir / f"bug-report-field-coverage{suffix}.svg").write_text(coverage_svg(rows, lang, mobile=False), encoding="utf-8")
        (args.output_dir / f"bug-report-field-coverage-mobile{suffix}.svg").write_text(coverage_svg(rows, lang, mobile=True), encoding="utf-8")
    (args.output_dir / "bug-report-linter-terminal.svg").write_text(terminal_svg(Path(".")), encoding="utf-8")
    (args.output_dir / "bug-report-linter-terminal-mobile.svg").write_text(terminal_svg(Path("."), mobile=True), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
