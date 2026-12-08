"""Regression checks for the generated config-validation evidence."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"

required = [
    "runs.json",
    "matrix.json",
    "pipeline-effective.txt",
    "pipeline-broken.txt",
    "config-merge-trace.json",
    "config-validation-matrix.svg",
    "config-validation-matrix.es.svg",
    "config-validation-matrix-mobile.svg",
    "config-validation-matrix-mobile.es.svg",
    "config-merge-provenance.svg",
    "config-merge-provenance.es.svg",
    "config-merge-provenance-mobile.svg",
    "config-merge-provenance-mobile.es.svg",
]
missing = [name for name in required if not (RESULTS / name).exists()]
assert not missing, f"missing evidence files: {missing}"

runs = json.loads((RESULTS / "runs.json").read_text(encoding="utf-8"))
assert len(runs["runs"]) == 25, len(runs["runs"])
assert sum(1 for run in runs["runs"] if run.get("harnessError")) == 0

trace = json.loads((RESULTS / "config-merge-trace.json").read_text(encoding="utf-8"))
rows = {row["path"]: row for row in trace["rows"]}
assert len(rows) == 10, len(rows)
assert rows["allowedOrigins"]["base"] == "[http://localhost:3000]"
assert rows["allowedOrigins"]["overlay"] == "[https://app.example.com]"
assert rows["allowedOrigins"]["final"] == "[https://app.example.com]"
assert rows["database.password"]["source"] == "environment"
assert rows["database.host"]["source"] == "prod overlay"
assert rows["database.username"]["source"] == "base"

for name, width, height in [
    ("config-merge-provenance.svg", 900, 520),
    ("config-merge-provenance.es.svg", 900, 520),
    ("config-merge-provenance-mobile.svg", 430, 1000),
    ("config-merge-provenance-mobile.es.svg", 430, 1000),
]:
    text = (RESULTS / name).read_text(encoding="utf-8")
    assert f'width="{width}" height="{height}"' in text, name
    assert "http://localhost:3000" in text, name

desktop = (RESULTS / "config-merge-provenance.svg").read_text(encoding="utf-8")
assert "http://localhost:3000" in desktop
assert "https://app.example.com" in desktop
assert re.search(r'<svg[^>]+viewBox="0 0 900 520"', desktop)
print("evidence checks passed")
