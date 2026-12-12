#!/usr/bin/env python3
"""Generate evidence graphics for the Helm render matrix."""

from __future__ import annotations

import csv
import re
from pathlib import Path
from xml.sax.saxutils import escape

FONT = "Inter,Arial"
MONO = "Consolas,Menlo,monospace"
INK = "#172033"
MUTED = "#5d6b82"
BORDER = "#d0d5dd"
PANEL = "#f8fafc"
BLUE = "#175cd3"
AMBER = "#b54708"
AMBER_BG = "#fff4e5"
GREEN = "#16803c"

LABELS = {
    "en": {
        "title": "Multi-document values: the one render difference",
        "title_mobile": "Multi-document values: Helm 3 vs 4",
        "subtitle": "Same -f input · measured {date} · generated from recorded stdout",
        "subtitle_mobile": "-f input · measured {date} · recorded stdout",
        "input_header": "Input values file",
        "input_caption": "one -f file, two YAML documents",
        "helm3_header": "Helm 3.22.2 output",
        "helm4_header": "Helm 4.3.3 output",
        "helm3_caption": "reads only the first document",
        "helm4_caption": "merges documents in order",
        "changed": "highlighted lines come from the second document",
        "footer": "Source: multidoc-values stdout for Helm 3/4 · normalized hashes {h3} / {h4}",
        "footer_mobile_1": "Source: multidoc-values stdout for Helm 3 and Helm 4",
        "footer_mobile_2": "normalized hashes {h3} / {h4}",
    },
    "es": {
        "title": "Values multi-document: la única diferencia de renderizado",
        "title_mobile": "Values multi-document: Helm 3 vs 4",
        "subtitle": "Mismo input -f · medido el {date} · generado desde stdout registrado",
        "subtitle_mobile": "Input -f · medido el {date} · stdout registrado",
        "input_header": "Archivo values de entrada",
        "input_caption": "un archivo -f, dos documentos YAML",
        "helm3_header": "Salida de Helm 3.22.2",
        "helm4_header": "Salida de Helm 4.3.3",
        "helm3_caption": "lee solo el primer documento",
        "helm4_caption": "fusiona documentos en orden",
        "changed": "las líneas destacadas vienen del segundo documento",
        "footer": "Fuente: stdout de multidoc-values en Helm 3/4 · hashes normalizados {h3} / {h4}",
        "footer_mobile_1": "Fuente: stdout de multidoc-values en Helm 3 y Helm 4",
        "footer_mobile_2": "hashes normalizados {h3} / {h4}",
    },
}


def text(x: int | float, y: int | float, value: str, size: int = 11, fill: str = INK,
         weight: int | None = None, family: str = FONT, anchor: str | None = None) -> str:
    attrs = [
        f'x="{x}"',
        f'y="{y}"',
        f'font-family="{family}"',
        f'font-size="{size}"',
        f'fill="{fill}"',
    ]
    if weight:
        attrs.append(f'font-weight="{weight}"')
    if anchor:
        attrs.append(f'text-anchor="{anchor}"')
    return f"<text {' '.join(attrs)}>{escape(value)}</text>"


def rect(x: int | float, y: int | float, width: int | float, height: int | float,
         fill: str, rx: int = 0, stroke: str | None = None, opacity: float | None = None) -> str:
    attrs = [f'x="{x}"', f'y="{y}"', f'width="{width}"', f'height="{height}"', f'fill="{fill}"']
    if rx:
        attrs.append(f'rx="{rx}"')
    if stroke:
        attrs.append(f'stroke="{stroke}"')
    if opacity is not None:
        attrs.append(f'opacity="{opacity}"')
    return f"<rect {' '.join(attrs)}/>"


def line(x1: int, y1: int, x2: int, y2: int, stroke: str = BORDER, width: int = 1) -> str:
    return f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{stroke}" stroke-width="{width}"/>'


def arrow_right(x: int, y: int) -> str:
    return (
        f'<line x1="{x}" y1="{y}" x2="{x + 24}" y2="{y}" stroke="{BLUE}" stroke-width="2"/>'
        f'<path d="M {x + 24} {y} L {x + 17} {y - 5} L {x + 17} {y + 5} Z" fill="{BLUE}"/>'
    )


def arrow_down(x: int, y: int) -> str:
    return (
        f'<line x1="{x}" y1="{y}" x2="{x}" y2="{y + 22}" stroke="{BLUE}" stroke-width="2"/>'
        f'<path d="M {x} {y + 22} L {x - 5} {y + 15} L {x + 5} {y + 15} Z" fill="{BLUE}"/>'
    )


def code_panel(x: int, y: int, width: int, height: int, header: str,
               lines: list[tuple[str, bool]], caption: str) -> list[str]:
    parts = [
        rect(x, y, width, height, "#ffffff", rx=8, stroke=BORDER),
        rect(x, y, width, 34, PANEL, rx=8, stroke=BORDER),
        text(x + 14, y + 22, header, size=12, weight=700),
    ]
    line_y = y + 54
    for value, changed in lines:
        if changed:
            parts.append(rect(x + 8, line_y - 13, width - 16, 20, AMBER_BG, rx=4))
        parts.append(text(x + 16, line_y, value, size=11, fill=AMBER if changed else INK, family=MONO))
        line_y += 23
    parts.append(text(x + 14, y + height - 12, caption, size=10, fill=MUTED))
    return parts


def svg_document(width: int, height: int, label: str, body: list[str]) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}">'
        f'<title>{escape(label)}</title>'
        + "".join(body)
        + "</svg>\n"
    )


def extract(pattern: str, source: str, name: str) -> str:
    match = re.search(pattern, source, re.MULTILINE)
    if not match:
        raise ValueError(f"Could not extract {name}")
    return match.group(1)


def load_data(root: Path) -> dict[str, str]:
    evidence = root / "evidence"
    helm3 = (evidence / "multidoc-values-helm3-stdout.txt").read_text(encoding="utf-8")
    helm4 = (evidence / "multidoc-values-helm4-stdout.txt").read_text(encoding="utf-8")
    values = (root / "cases" / "values" / "multidoc.yaml").read_text(encoding="utf-8").splitlines()
    environment = (evidence / "environment.txt").read_text(encoding="utf-8")
    rows = list(csv.DictReader((evidence / "render-matrix.csv").open(encoding="utf-8", newline="")))
    hashes = {
        row["helm_label"]: row["normalized_sha256"][:12]
        for row in rows
        if row["scenario"] == "multidoc-values"
    }
    if set(hashes) != {"helm3", "helm4"}:
        raise ValueError("Missing multidoc-values hashes for helm3 or helm4")

    return {
        "date": extract(r"generated_at_utc: (\d{4}-\d{2}-\d{2})", environment, "measurement date"),
        "input_lines": values,
        "h3_replicas": extract(r"^  replicas: (\d+)$", helm3, "Helm 3 replicas"),
        "h4_replicas": extract(r"^  replicas: (\d+)$", helm4, "Helm 4 replicas"),
        "h3_type": extract(r"^  type: (\w+)$", helm3, "Helm 3 service type"),
        "h4_type": extract(r"^  type: (\w+)$", helm4, "Helm 4 service type"),
        "h3_log": extract(r"^  LOG_LEVEL: \"([^\"]+)\"$", helm3, "Helm 3 log level"),
        "h4_log": extract(r"^  LOG_LEVEL: \"([^\"]+)\"$", helm4, "Helm 4 log level"),
        "h3_hash": hashes["helm3"],
        "h4_hash": hashes["helm4"],
    }


def output_lines(data: dict[str, str], helm: str) -> list[tuple[str, bool]]:
    service_type = data[f"{helm}_type"]
    log_level = data[f"{helm}_log"]
    replicas = data[f"{helm}_replicas"]
    return [
        (f"replicas: {replicas}", False),
        (f"type: {service_type}", service_type == "LoadBalancer"),
        (f'LOG_LEVEL: "{log_level}"', log_level == "debug"),
    ]


def desktop_svg(data: dict[str, str], lang: str) -> str:
    labels = LABELS[lang]
    width, height = 680, 356
    body = [
        rect(0, 0, width, height, "#ffffff"),
        text(16, 30, labels["title"], size=19, weight=700),
        text(16, 52, labels["subtitle"].format(date=data["date"]), size=11, fill=MUTED),
        rect(16, 63, 14, 8, AMBER_BG, rx=2, stroke=AMBER),
        text(36, 71, labels["changed"], size=10, fill=MUTED),
    ]
    input_lines = [(line, line in {"  type: LoadBalancer", "  LOG_LEVEL: debug"}) for line in data["input_lines"]]
    body += code_panel(16, 88, 200, 204, labels["input_header"], input_lines, labels["input_caption"])
    body.append(arrow_right(224, 184))
    body += code_panel(256, 88, 190, 154, labels["helm3_header"], output_lines(data, "h3"), labels["helm3_caption"])
    body.append(arrow_right(454, 157))
    body += code_panel(486, 88, 178, 154, labels["helm4_header"], output_lines(data, "h4"), labels["helm4_caption"])
    body.append(line(16, 315, 664, 315))
    body.append(text(16, 338, labels["footer"].format(h3=data["h3_hash"], h4=data["h4_hash"]), size=10, fill=MUTED))
    return svg_document(width, height, labels["title"], body)


def mobile_svg(data: dict[str, str], lang: str) -> str:
    labels = LABELS[lang]
    width, height = 360, 680
    body = [
        rect(0, 0, width, height, "#ffffff"),
        text(16, 30, labels["title_mobile"], size=17, weight=700),
        text(16, 51, labels["subtitle_mobile"].format(date=data["date"]), size=10, fill=MUTED),
        rect(16, 62, 14, 8, AMBER_BG, rx=2, stroke=AMBER),
        text(36, 70, labels["changed"], size=9, fill=MUTED),
    ]
    input_lines = [(line, line in {"  type: LoadBalancer", "  LOG_LEVEL: debug"}) for line in data["input_lines"]]
    body += code_panel(16, 86, 328, 204, labels["input_header"], input_lines, labels["input_caption"])
    body.append(arrow_down(180, 296))
    body += code_panel(16, 326, 328, 136, labels["helm3_header"], output_lines(data, "h3"), labels["helm3_caption"])
    body.append(arrow_down(180, 468))
    body += code_panel(16, 496, 328, 136, labels["helm4_header"], output_lines(data, "h4"), labels["helm4_caption"])
    body.append(text(16, 656, labels["footer_mobile_1"], size=9, fill=MUTED))
    body.append(text(16, 672, labels["footer_mobile_2"].format(h3=data["h3_hash"], h4=data["h4_hash"]), size=9, fill=MUTED))
    return svg_document(width, height, labels["title_mobile"], body)


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    evidence = root / "evidence"
    data = load_data(root)
    for lang in ("en", "es"):
        suffix = "" if lang == "en" else ".es"
        (evidence / f"helm-multidoc-values-render-diff{suffix}.svg").write_text(
            desktop_svg(data, lang), encoding="utf-8", newline="\n"
        )
        (evidence / f"helm-multidoc-values-render-diff-mobile{suffix}.svg").write_text(
            mobile_svg(data, lang), encoding="utf-8", newline="\n"
        )
    print("Wrote 4 SVG evidence graphics to evidence/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
