#!/usr/bin/env python3
"""Re-run the reproducible evidence chain for the weekly ops review companion."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON = sys.executable


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [PYTHON, *args],
        cwd=ROOT,
        text=True,
        encoding="utf-8",
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def require(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def main() -> int:
    summary_run = run("summarize-week.py", "week.example.json")
    require(summary_run.returncode == 0, f"summarize-week failed: {summary_run.stderr}")
    expected_summary = (ROOT / "summary.expected.md").read_text(encoding="utf-8")
    require(summary_run.stdout == expected_summary, "summary output no longer matches summary.expected.md")

    with tempfile.TemporaryDirectory() as tmp:
        rendered = Path(tmp) / "weekly-ops-review.example.md"
        render_run = run("render-weekly-ops-example.py", "week.example.json", str(rendered))
        require(render_run.returncode == 0, f"render-weekly-ops-example failed: {render_run.stderr}")
        expected_example = (ROOT / "weekly-ops-review.example.md").read_text(encoding="utf-8")
        require(rendered.read_text(encoding="utf-8") == expected_example, "rendered example no longer matches weekly-ops-review.example.md")

        evidence_tmp = Path(tmp) / "evidence"
        evidence_run = run("render-evidence-assets.py", "--output-dir", str(evidence_tmp))
        require(evidence_run.returncode == 0, f"render-evidence-assets failed: {evidence_run.stderr}")
        evidence_dir = ROOT / "evidence"
        expected_names = sorted(path.name for path in evidence_dir.glob("*.svg"))
        generated_names = sorted(path.name for path in evidence_tmp.glob("*.svg"))
        require(generated_names == expected_names, "generated evidence asset names do not match evidence/")
        for name in expected_names:
            require(
                (evidence_tmp / name).read_bytes() == (evidence_dir / name).read_bytes(),
                f"generated evidence asset {name} no longer matches evidence/",
            )

    valid_run = run("validate-weekly-ops-review.py", "weekly-ops-review.example.md")
    require(valid_run.returncode == 0, "filled example should pass validation")

    for filename in ("weekly-ops-review.md", "weekly-ops-review.es.md", "weekly-ops-review.bad.md"):
        invalid_run = run("validate-weekly-ops-review.py", filename)
        require(invalid_run.returncode == 1, f"{filename} should fail validation")

    print("PASS companion verification")
    print("- summary fixture output matches summary.expected.md")
    print("- rendered example matches weekly-ops-review.example.md")
    print("- regenerated SVG evidence matches evidence/ exactly")
    print("- validator passes the filled example")
    print("- validator rejects the EN/ES blank templates and weekly-ops-review.bad.md")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError as exc:
        print(f"FAIL companion verification: {exc}", file=sys.stderr)
        sys.exit(1)
