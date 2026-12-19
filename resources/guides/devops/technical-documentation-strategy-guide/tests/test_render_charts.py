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
