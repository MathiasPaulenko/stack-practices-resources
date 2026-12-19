"""Regression tests for deterministic evidence-chart rendering."""

from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "render_docs_drift_charts.py"


def test_renderer_produces_bilingual_desktop_and_mobile_svgs(tmp_path: Path) -> None:
    output = tmp_path / "results"
    subprocess.run([sys.executable, str(SCRIPT), "--output-dir", str(output)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    expected = {
        "docs-drift-cochange.svg",
        "docs-drift-cochange.es.svg",
        "docs-drift-cochange-mobile.svg",
        "docs-drift-cochange-mobile.es.svg",
        "docs-control-coverage.svg",
        "docs-control-coverage.es.svg",
        "docs-control-coverage-mobile.svg",
        "docs-control-coverage-mobile.es.svg",
        "docs-drift-inflation.svg",
        "docs-drift-inflation.es.svg",
        "docs-drift-inflation-mobile.svg",
        "docs-drift-inflation-mobile.es.svg",
    }
    assert {path.name for path in output.glob("*.svg")} == expected
    chart = (output / "docs-drift-cochange.svg").read_text(encoding="utf-8")
    assert "Documentation drift varies by repository" in chart
    assert "Measured 2026-12-19" in chart
    assert "fastapi/fastapi" in chart


def test_summary_data_has_one_row_per_manifest_repo() -> None:
    rows = list(csv.DictReader((ROOT / "data" / "docs-drift-summary.csv").open(encoding="utf-8")))
    manifest = list(csv.DictReader((ROOT / "data" / "public-repos.csv").open(encoding="utf-8")))
    assert len(rows) == len(manifest) == 8
    assert {row["repo"] for row in rows} == {"backstage/backstage", "django/django", "fastapi/fastapi", "grafana/grafana", "hashicorp/terraform", "kubernetes/kubernetes", "react/react", "microsoft/vscode"}


def test_scatter_labels_stay_inside_canvas_and_avoid_dots(tmp_path: Path) -> None:
    import re

    output = tmp_path / "results"
    subprocess.run([sys.executable, str(SCRIPT), "--output-dir", str(output)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    repos = {"backstage/backstage", "django/django", "fastapi/fastapi", "grafana/grafana", "hashicorp/terraform", "kubernetes/kubernetes", "react/react", "microsoft/vscode"}
    for name in ["docs-drift-cochange.svg", "docs-drift-cochange-mobile.svg"]:
        chart = (output / name).read_text(encoding="utf-8")
        width = int(re.search(r'width="(\d+)"', chart).group(1))
        font_size = 10.5 if "mobile" in name else 11.3
        char_w = font_size * 0.58
        dots = re.findall(r'<circle cx="([\d.]+)" cy="([\d.]+)" r="8"', chart)
        labels = []
        for match in re.finditer(r'<text ([^>]+)>([a-z]+/[a-z]+)</text>', chart):
            attrs, repo = match.group(1), match.group(2)
            x = float(re.search(r'x="([\d.]+)"', attrs).group(1))
            y = float(re.search(r'y="([\d.]+)"', attrs).group(1))
            anchor_match = re.search(r'text-anchor="(\w+)"', attrs)
            anchor = anchor_match.group(1) if anchor_match else "start"
            if repo not in repos:
                continue
            w = len(repo) * char_w
            x0 = x - w / 2 if anchor == "middle" else (x - w if anchor == "end" else x)
            labels.append((repo, x0, x0 + w, y - font_size * 0.85, y + font_size * 0.25))
        assert len(labels) == 8, f"{name}: expected 8 repo labels, got {len(labels)}"
        for repo, x0, x1, y0, y1 in labels:
            assert x0 >= 2 and x1 <= width - 2, f"{name}: {repo} label escapes canvas x[{x0:.0f},{x1:.0f}] of {width}"
            for cx, cy in dots:
                cx, cy = float(cx), float(cy)
                if x0 < cx + 10 and x1 > cx - 10 and y0 < cy + 10 and y1 > cy - 10:
                    owning = min(labels, key=lambda lbl: abs(lbl[1] - cx) + abs(lbl[3] - cy))
                    assert repo == owning[0] or (cx, cy) == (x0 - 8, y0), f"{name}: {repo} label overlaps a foreign dot at ({cx},{cy})"
        for i in range(len(labels)):
            for j in range(i):
                a, b = labels[i], labels[j]
                assert not (a[1] < b[2] and a[2] > b[1] and a[3] < b[4] and a[4] > b[3]), f"{name}: labels {a[0]} and {b[0]} overlap"


def test_mobile_heatmap_labels_stay_inside_canvas(tmp_path: Path) -> None:
    import re

    output = tmp_path / "results"
    subprocess.run([sys.executable, str(SCRIPT), "--output-dir", str(output)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    chart = (output / "docs-control-coverage-mobile.svg").read_text(encoding="utf-8")
    width = int(re.search(r'width="(\d+)"', chart).group(1))
    row_labels = re.findall(r'<text x="([\d.]+)" y="[\d.]+"[^>]*text-anchor="end"[^>]*>([a-z]+)</text>', chart)
    assert len(row_labels) == 8, f"expected 8 row labels, got {len(row_labels)}"
    for x, label in row_labels:
        start = float(x) - len(label) * 10.6 * 0.58
        assert start >= 2, f"row label {label} clipped: starts at {start:.0f}px"
        assert float(x) <= width - 2
    rotated = re.findall(r'transform="rotate\(-90 [^"]+\)"[^>]*>([^<]+)</text>', chart)
    assert len(rotated) == 6, f"expected 6 rotated column headers, got {len(rotated)}"
    for match in re.finditer(r'<text x="[\d.]+" y="([\d.]+)" transform="rotate\(-90 [^"]+\)"[^>]*>([^<]+)</text>', chart):
        top_extent = float(match.group(1)) - len(match.group(2)) * 9.5 * 0.58
        assert top_extent >= 96, f"header {match.group(2)} collides with subtitle zone (top extent {top_extent:.0f}px)"

def test_inflation_chart_labels_and_legend_stay_inside_canvas(tmp_path: Path) -> None:
    import re

    output = tmp_path / "results"
    subprocess.run([sys.executable, str(SCRIPT), "--output-dir", str(output)], check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    for name in ["docs-drift-inflation.svg", "docs-drift-inflation-mobile.svg", "docs-drift-inflation.es.svg", "docs-drift-inflation-mobile.es.svg"]:
        chart = (output / name).read_text(encoding="utf-8")
        width = int(re.search(r'width="(\d+)"', chart).group(1))
        height = int(re.search(r'height="(\d+)"', chart).group(1))
        for match in re.finditer(r'<text x="(-?[\d.]+)" y="(-?[\d.]+)"[^>]*>([^<]+)</text>', chart):
            x, y, value = float(match.group(1)), float(match.group(2)), match.group(3)
            anchor_match = re.search(r'text-anchor="(\w+)"', match.group(0))
            anchor = anchor_match.group(1) if anchor_match else "start"
            size_match = re.search(r'font-size="([\d.]+)"', match.group(0))
            size = float(size_match.group(1)) if size_match else 12.0
            text_w = len(value) * size * 0.52
            x0 = x - text_w / 2 if anchor == "middle" else (x - text_w if anchor == "end" else x)
            assert x0 >= 0 and x0 + text_w <= width, f"{name}: text {value!r} escapes canvas x[{x0:.0f},{x0 + text_w:.0f}] of {width}"
            assert 0 <= y <= height, f"{name}: text {value!r} escapes canvas vertically at y={y:.0f} of {height}"
        connectors = re.findall(r'<line x1="[\d.]+" y1="[\d.]+" x2="[\d.]+" y2="[\d.]+" stroke="#[0-9a-f]+" stroke-width="3"', chart)
        assert len(connectors) == 2, f"{name}: expected exactly 2 inflation connectors (fastapi, django), got {len(connectors)}"
