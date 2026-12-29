"""Exercise the fixed corpus in-process so coverage can measure branch reach."""

import json
from pathlib import Path

import refactored_report

cases = json.loads((Path(__file__).parent / "corpus.json").read_text(encoding="utf-8"))["cases"]
for case in cases:
    refactored_report.render_report(case["input"])
print(f"rendered {len(cases)} cases")
