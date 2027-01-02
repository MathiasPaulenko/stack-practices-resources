"""Contract tests for the real MongoDB indexing lab outputs."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUTS = ROOT / "outputs"
EXPECTED_INDEX_COUNTS = [0, 1, 3, 6]


def load_output(name: str) -> dict:
    return json.loads((OUTPUTS / name).read_text(encoding="utf-8"))


def test_required_outputs_exist() -> None:
    required = [
        "methodology.json",
        "esr-explain.json",
        "covered-query.json",
        "partial-index.json",
        "multikey-index.json",
        "hide-index.json",
        "write-cost.json",
        "write-cost.csv",
        "run-log.txt",
        "esr-summary.txt",
        "covered-partial-summary.txt",
        "covered-summary.txt",
        "partial-summary.txt",
        "operational-summary.txt",
        "write-cost-summary.txt",
        "example-validation.json",
        "ttl-deletion.json",
        "ttl-summary.txt",
        "index-size-anatomy.json",
        "index-size-summary.txt",
    ]
    missing = [name for name in required if not (OUTPUTS / name).exists()]
    assert not missing, f"missing outputs: {missing}"


def test_methodology_is_fixed_provenance_not_volatile_metadata() -> None:
    methodology = load_output("methodology.json")
    assert methodology["seed"] == 20270102
    assert methodology["mongoImage"].startswith("mongo:8.0")
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", methodology["measuredAt"])
    assert "generatedAt" not in methodology
    assert methodology["writeBenchmark"]["rounds"] >= 3
    assert methodology["writeBenchmark"]["documentsPerRound"] >= 10000
    assert methodology["writeBenchmark"]["updatePayloadFields"] == [
        "status",
        "createdAt",
        "customerId",
        "total",
        "email",
        "region",
    ]
    assert methodology["writeBenchmark"]["configurationOrder"] == "deterministic shuffle per round"


def test_esr_experiment_proves_sort_behavior_and_scan_reduction() -> None:
    data = load_output("esr-explain.json")
    configurations = data["configurations"]
    assert set(configurations) == {"no_index", "wrong_order", "esr"}

    no_index = configurations["no_index"]
    wrong_order = configurations["wrong_order"]
    esr = configurations["esr"]

    assert "COLLSCAN" in no_index["stages"]
    assert "SORT" in wrong_order["stages"]
    assert "SORT" not in esr["stages"]
    assert esr["executionStats"]["totalKeysExamined"] > 0
    assert wrong_order["executionStats"]["totalKeysExamined"] > 0
    assert esr["executionStats"]["totalDocsExamined"] < no_index["executionStats"]["totalDocsExamined"]
    assert esr["indexKeys"] == {"status": 1, "createdAt": -1, "total": 1}
    assert wrong_order["indexKeys"] == {"status": 1, "total": 1, "createdAt": -1}


def test_covered_query_experiment_proves_id_projection_breaks_covering() -> None:
    data = load_output("covered-query.json")
    covered = data["withoutId"]
    with_id = data["withId"]

    assert covered["executionStats"]["nReturned"] > 0
    assert covered["executionStats"]["totalDocsExamined"] == 0
    assert covered["hasFetch"] is False
    assert with_id["executionStats"]["totalDocsExamined"] == with_id["executionStats"]["nReturned"]
    assert with_id["hasFetch"] is True


def test_partial_index_experiment_proves_predicate_guarantee() -> None:
    data = load_output("partial-index.json")
    guaranteed = data["guaranteed"]
    not_guaranteed = data["notGuaranteed"]

    assert guaranteed["usedPartialIndex"] is True
    assert guaranteed["executionStats"]["totalKeysExamined"] > 0
    assert not_guaranteed["usedPartialIndex"] is False
    assert "COLLSCAN" in not_guaranteed["stages"]


def test_multikey_experiment_proves_array_indexing_and_compound_limit() -> None:
    data = load_output("multikey-index.json")
    assert data["singleArrayIndex"]["usedIndex"] is True
    assert data["singleArrayIndex"]["isMultikey"] is True
    assert data["compoundViolation"]["ok"] is False
    assert data["compoundViolation"]["errorCode"] not in (0, None)
    assert "parallel arrays" in data["compoundViolation"]["errmsg"].lower()


def test_hide_index_experiment_proves_reversible_plan_change() -> None:
    data = load_output("hide-index.json")
    assert data["beforeHide"]["usedIndex"] is True
    assert data["whileHidden"]["usedIndex"] is False
    assert "COLLSCAN" in data["whileHidden"]["stages"]
    assert data["afterUnhide"]["usedIndex"] is True


def test_write_cost_dataset_has_real_rounds_and_growing_index_size() -> None:
    data = load_output("write-cost.json")
    rows = data["configurations"]
    assert [row["indexCount"] for row in rows] == EXPECTED_INDEX_COUNTS
    sizes = [row["totalIndexSizeBytes"] for row in rows]
    assert sizes == sorted(sizes)
    assert sizes[-1] > sizes[0]
    assert rows[0]["insert"]["operationsPerSecond"] > rows[-1]["insert"]["operationsPerSecond"]
    assert rows[0]["update"]["operationsPerSecond"] > rows[-1]["update"]["operationsPerSecond"]
    for row in rows:
        assert row["insert"]["rounds"] >= 3
        assert row["update"]["rounds"] >= 3
        assert row["insert"]["medianSeconds"] > 0
        assert row["update"]["medianSeconds"] > 0
        assert row["insert"]["operationsPerSecond"] > 0
        assert row["update"]["operationsPerSecond"] > 0

    csv_lines = (OUTPUTS / "write-cost.csv").read_text(encoding="utf-8").strip().splitlines()
    assert len(csv_lines) == 1 + len(rows) * data["roundsPerConfiguration"] * 2


def test_copyable_examples_executed_against_mongodb() -> None:
    data = load_output("example-validation.json")
    assert data["database"] == "app"
    post_checks = data["postChecks"]
    assert post_checks["userCount"] == 100
    assert post_checks["statusLookupHidden"] is False
    assert post_checks["coveredIndexExists"] is True
    assert post_checks["partialIndexExists"] is True
    assert post_checks["esrIndexExists"] is True

    scripts = {row["script"]: row for row in data["scripts"]}
    assert set(scripts) == {
        "esr-query.js",
        "covered-query.js",
        "partial-index.js",
        "hide-index.js",
    }
    for row in scripts.values():
        assert row["returnCode"] == 0
        assert len(row["sha256"]) == 64


def test_localized_chart_variants_exist() -> None:
    charts = OUTPUTS / "charts"
    expected = []
    for stem in ["mongodb-indexing-esr-impact", "mongodb-indexing-write-cost"]:
        for lang in ["en", "es"]:
            expected.append(f"{stem}-{lang}.svg")
            expected.append(f"{stem}-{lang}-mobile.svg")
    missing = [name for name in expected if not (charts / name).exists()]
    assert not missing, f"missing charts: {missing}"

    desktop = (charts / "mongodb-indexing-write-cost-en.svg").read_text(encoding="utf-8")
    mobile = (charts / "mongodb-indexing-write-cost-es-mobile.svg").read_text(encoding="utf-8")
    assert "Write cost grows with index count" in desktop
    assert "Coste de escritura por índices" in mobile
    assert "Indexed-field updates are the primary signal" in desktop
    assert "insert · directional" in desktop
    assert "update · indexed fields" in desktop
    assert "updates de campos indexados son la señal" in mobile

def test_write_cost_summary_marks_insert_timings_as_directional() -> None:
    summary = (OUTPUTS / "write-cost-summary.txt").read_text(encoding="utf-8")
    assert "indexed-field updates are the stronger signal" in summary
    assert "insert timings are directional" in summary

def test_ttl_experiment_proves_asynchronous_deletion() -> None:
    data = load_output("ttl-deletion.json")
    stats = data["stats"]
    groups = data["groups"]

    assert stats["insertedCount"] == sum(group["inserted"] for group in groups)
    assert stats["deletedCount"] == stats["insertedCount"]
    assert stats["completedWithinCap"] is True
    for group in groups:
        assert group["deletedAt"] is not None
        assert group["lagSeconds"] >= 0

    # The core evidence: deletion lag is tens of seconds, not milliseconds.
    assert stats["lagMedianSeconds"] > 10
    assert stats["lagMaxSeconds"] < stats["capSeconds"]

    # The deletion happens in sweeper passes, not continuously: the timeline
    # must show long plateaus, not a document-by-document trickle.
    timeline = data["timeline"]
    remaining = [point["remaining"] for point in timeline]
    assert remaining == sorted(remaining, reverse=True)
    plateaus = sum(1 for before, after in zip(remaining, remaining[1:]) if before == after)
    assert plateaus > len(remaining) // 2


def test_ttl_summary_is_copyable_excerpt_with_measured_lag() -> None:
    summary = (OUTPUTS / "ttl-summary.txt").read_text(encoding="utf-8")
    assert "TTL deletion experiment" in summary
    assert "median lag" in summary
    assert "asynchronous" in summary


def test_index_size_anatomy_proves_multikey_entry_multiplication() -> None:
    data = load_output("index-size-anatomy.json")
    scaling = data["multikeyScaling"]
    assert scaling["documentsPerCollection"] >= 5000
    sizes = {entry["arrayLength"]: entry["indexSizeBytes"] for entry in scaling["collections"]}
    assert set(sizes) == {1, 5, 20}
    # Same documents, same fields: only array cardinality differs, so index
    # size must grow with it. If entries did not multiply per element,
    # the three sizes would be statistically indistinguishable.
    assert sizes[5] > sizes[1]
    assert sizes[20] > sizes[5]
    assert sizes[20] > sizes[1] * 3


def test_index_size_anatomy_compares_wildcard_with_targeted_on_same_corpus() -> None:
    data = load_output("index-size-anatomy.json")
    comparison = data["wildcardVsTargeted"]
    assert comparison["documents"] >= 5000
    wildcard = comparison["wildcardIndex"]["sizeBytes"]
    targeted = comparison["targetedCompoundIndex"]["sizeBytes"]
    assert wildcard > targeted
    summary = (OUTPUTS / "index-size-summary.txt").read_text(encoding="utf-8")
    assert "multikey" in summary
    assert "wildcard" in summary

