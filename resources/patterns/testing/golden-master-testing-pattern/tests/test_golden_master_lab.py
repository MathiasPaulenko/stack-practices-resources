import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import legacy_report
import refactored_report
from oracle import business_projection


def load_cases():
    return json.loads((ROOT / "corpus.json").read_text(encoding="utf-8"))["cases"]


def test_corpus_is_reproducible():
    completed = subprocess.run(
        [sys.executable, "generate_corpus.py", "--check"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_legacy_and_refactored_outputs_are_identical_with_fixed_metadata():
    mismatches = []
    for case in load_cases():
        legacy = legacy_report.render_report(case["input"], trace_id="fixed", generated_at="fixed-date")
        refactored = refactored_report.render_report(case["input"], trace_id="fixed", generated_at="fixed-date")
        if legacy != refactored:
            mismatches.append(case["id"])
    assert mismatches == []


def test_refactored_matches_baseline_with_business_oracle_despite_metadata_noise():
    baseline_cases = json.loads((ROOT / "golden_master.json").read_text(encoding="utf-8"))["cases"]
    mismatches = []
    for case in baseline_cases:
        candidate = refactored_report.render_report(
            case["input"],
            trace_id="verification-noise",
            generated_at="2026-12-29T03:00:00+00:00",
        )
        if business_projection(candidate) != business_projection(case["output"]):
            mismatches.append(case["id"])
    assert mismatches == []


def test_mutation_matrix_control_rows_match_expected_oracle_behavior():
    matrix = json.loads((ROOT / "outputs" / "mutation-matrix.json").read_text(encoding="utf-8"))
    rows = {row["mutation"]: row for row in matrix["rows"]}

    baseline = rows["baseline-no-mutation"]["oracles"]
    assert all(value["changedCases"] == 0 for value in baseline.values())

    noise = rows["uncontrolled-metadata-no-mutation"]["oracles"]
    assert noise["raw"]["changedPct"] == 100.0
    assert noise["scrubbed"]["changedCases"] == 0
    assert noise["business"]["changedCases"] == 0

    formatting = rows["money-format-three-decimals"]["oracles"]
    assert formatting["scrubbed"]["changedPct"] == 98.75
    assert formatting["business"]["changedCases"] == 0

    threshold = rows["status-threshold-lowered"]["oracles"]
    assert threshold["business"]["changedByStratum"] == {
        "random": 12,
        "status-threshold": 8,
        "vip-discount-cap": 1,
    }
