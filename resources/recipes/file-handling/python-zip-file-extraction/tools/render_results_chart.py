"""Render the fixture decision matrix as dependency-free static SVG."""

from __future__ import annotations

import json
from pathlib import Path
from xml.sax.saxutils import escape


CATEGORIES = {
    "accepted": "Accepted",
    "path": "Path",
    "archive": "Archive",
    "invalid": "Malformed",
}
SPANISH_CATEGORIES = {
    "accepted": "Aceptados",
    "path": "Paths",
    "archive": "Archivo",
    "invalid": "Corrupto",
}


def category_for(result: dict[str, object]) -> str:
    if result["decision"] == "accepted":
        return "accepted"
    reason = str(result["reason"])
    if reason.startswith(("unsafe path:", "drive path:")):
        return "path"
    if reason == "File is not a zip file":
        return "invalid"
    return "archive"


def render_chart(
    results_path: Path, output_dir: Path, mobile: bool, locale: str = "en"
) -> None:
    results = json.loads(results_path.read_text(encoding="utf-8"))
    counts = {key: 0 for key in CATEGORIES}
    for result in results:
        counts[category_for(result)] += 1

    expected = {"accepted": 2, "path": 3, "archive": 5, "invalid": 1}
    if counts != expected:
        raise ValueError(f"Unexpected result distribution: {counts}")

    output_dir.mkdir(parents=True, exist_ok=True)
    stem = "results-chart-mobile" if mobile else "results-chart"
    if locale == "es":
        stem += ".es"
    output = output_dir / f"{stem}.svg"
    width, height = (420, 360) if mobile else (760, 380)
    margin = {"top": 62, "right": 24, "bottom": 98, "left": 52}
    plot_width = width - margin["left"] - margin["right"]
    plot_height = height - margin["top"] - margin["bottom"]
    bar_width = plot_width / len(counts) * 0.58
    step = plot_width / len(counts)
    colors = ["#2563eb", "#d97706", "#0f766e", "#b42318"]

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'<title id="title">{"Fixture decisions" if locale == "en" else "Decisiones de fixtures"}</title>',
        f'<desc id="desc">{"Two accepted archives, three path-policy rejections, five archive-policy rejections, and one malformed archive." if locale == "en" else "Dos archivos aceptados, tres rechazos de paths, cinco rechazos de política del archivo y un ZIP corrupto."}</desc>',
        '<rect width="100%" height="100%" fill="#ffffff"/>',
        f'<text x="{margin["left"]}" y="32" fill="#172033" '
        'font-family="Trebuchet MS, Arial, sans-serif" font-size="20" '
        f'font-weight="700">{"Fixture decisions" if locale == "en" else "Decisiones de fixtures"}</text>',
    ]
    for tick in range(7):
        y = margin["top"] + plot_height - (tick / 6) * plot_height
        parts.append(
            f'<line x1="{margin["left"]}" y1="{y:.1f}" '
            f'x2="{width - margin["right"]}" y2="{y:.1f}" '
            'stroke="#d7dce5" stroke-width="1"/>'
        )
        parts.append(
            f'<text x="{margin["left"] - 12}" y="{y + 5:.1f}" text-anchor="end" '
            'fill="#526071" font-family="Trebuchet MS, Arial, sans-serif" '
            f'font-size="12">{tick}</text>'
        )

    labels = CATEGORIES if locale == "en" else SPANISH_CATEGORIES
    for index, (key, label) in enumerate(labels.items()):
        value = counts[key]
        x = margin["left"] + step * index + (step - bar_width) / 2
        bar_height = value / 6 * plot_height
        y = margin["top"] + plot_height - bar_height
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_width:.1f}" '
            f'height="{bar_height:.1f}" rx="4" fill="{colors[index]}"/>'
        )
        parts.append(
            f'<text x="{x + bar_width / 2:.1f}" y="{y - 10:.1f}" '
            'text-anchor="middle" fill="#172033" font-family="Trebuchet MS, Arial, sans-serif" '
            f'font-size="16" font-weight="700">{value}</text>'
        )
        label_lines = [label]
        tspans = "".join(
            f'<tspan x="{x + bar_width / 2:.1f}" dy="{index * 15}">{escape(line)}</tspan>'
            for index, line in enumerate(label_lines)
        )
        parts.append(
            f'<text x="{x + bar_width / 2:.1f}" y="{height - 54}" '
            'text-anchor="middle" fill="#526071" font-family="Trebuchet MS, Arial, sans-serif" '
            f'font-size="12">{tspans}</text>'
        )

    parts.extend(
        [
            f'<line x1="{margin["left"]}" y1="{margin["top"] + plot_height}" '
            f'x2="{width - margin["right"]}" y2="{margin["top"] + plot_height}" '
            'stroke="#172033" stroke-width="1.5"/>',
            f'<text x="{width / 2}" y="{height - 16}" text-anchor="middle" '
            'fill="#526071" font-family="Trebuchet MS, Arial, sans-serif" '
            f'font-size="12">{"Measured fixture decisions" if locale == "en" else "Decisiones medidas de fixtures"}</text>',
            "</svg>",
        ]
    )
    output.write_text("\n".join(parts) + "\n", encoding="utf-8")


def main() -> None:
    root = Path(__file__).parents[1]
    output_dir = root / "evidence"
    results_path = output_dir / "results.json"
    render_chart(results_path, output_dir, mobile=False)
    render_chart(results_path, output_dir, mobile=True)
    render_chart(results_path, output_dir, mobile=False, locale="es")
    render_chart(results_path, output_dir, mobile=True, locale="es")
    print("rendered EN/ES desktop and mobile evidence charts")


if __name__ == "__main__":
    main()
