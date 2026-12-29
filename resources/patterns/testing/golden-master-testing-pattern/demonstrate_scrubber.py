"""Produce a stable excerpt showing why volatile fields need an explicit scrubber."""

import difflib
import json
from pathlib import Path

import refactored_report
from oracle import scrub_metadata

ROOT = Path(__file__).parent
OUTPUT_PATH = ROOT / "outputs" / "scrubber-demonstration.txt"


def first_business_case() -> dict:
    cases = json.loads((ROOT / "corpus.json").read_text(encoding="utf-8"))["cases"]
    return next(case["input"] for case in cases if case["stratum"] == "random")


def main() -> int:
    invoice = first_business_case()
    captured = refactored_report.render_report(
        invoice,
        trace_id="capture-6f0f0a",
        generated_at="2026-12-29T00:00:00+00:00",
    )
    rerun = refactored_report.render_report(
        invoice,
        trace_id="verify-91c42d",
        generated_at="2026-12-29T01:00:00+00:00",
    )
    diff = "\n".join(
        difflib.unified_diff(
            captured.splitlines(),
            rerun.splitlines(),
            fromfile="captured",
            tofile="rerun",
            lineterm="",
        )
    )
    scrubbed_match = scrub_metadata(captured) == scrub_metadata(rerun)
    text = (
        "Controlled metadata demonstration, measured 2026-12-29\n"
        "Same input, same implementation; only trace_id and generated_at change.\n\n"
        "Raw unified diff:\n"
        f"{diff}\n\n"
        "After scrub_metadata():\n"
        f"{scrub_metadata(rerun)}\n"
        f"scrubbed outputs equal: {str(scrubbed_match).lower()}\n"
    )
    OUTPUT_PATH.write_text(text, encoding="utf-8", newline="\n")
    print("wrote scrubber demonstration")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
