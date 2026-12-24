from __future__ import annotations

import csv
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts.analyze_reranker_shift import classify  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def test_reranker_shift_summary_is_derived_from_per_query_rows() -> None:
    per_query = read_csv(ROOT / "artifacts" / "reranker" / "reranker-per-query.csv")
    summary_rows = read_csv(ROOT / "artifacts" / "reranker" / "reranker-shift-summary.csv")
    shift_rows = read_csv(ROOT / "artifacts" / "reranker" / "reranker-rank-shift.csv")

    assert len(shift_rows) == 60
    indexed = {
        (row["embedding_model"], row["mode"], row["qid"]): row
        for row in per_query
    }
    expected_counts: dict[str, Counter[str]] = defaultdict(Counter)
    for row in shift_rows:
        vector = indexed[(row["embedding_model"], "vector", row["qid"])]
        reranked = indexed[(row["embedding_model"], "vector+cross-encoder", row["qid"])]
        assert row["outcome"] == classify(vector, reranked)
        assert int(row["vector_rank_target"]) == int(vector["rank_target"])
        assert int(row["reranked_rank_target"]) == int(reranked["rank_target"])
        expected_counts[row["embedding_model"]][row["outcome"]] += 1

    fields = [
        "rescued_into_top5",
        "still_missed",
        "lost_from_top5",
        "improved_within_top5",
        "unchanged",
        "demoted_within_top5",
    ]
    assert len(summary_rows) == 2
    for summary in summary_rows:
        model = summary["embedding_model"]
        for field in fields:
            assert int(summary[field]) == expected_counts[model][field]
        assert sum(int(summary[field]) for field in fields) == 30


def test_generation_latency_artifact_is_internally_consistent() -> None:
    rows = read_csv(ROOT / "artifacts" / "generation" / "generation-latency-per-query.csv")
    summary = read_csv(ROOT / "artifacts" / "generation" / "generation-latency-summary.csv")[0]
    metadata = json.loads(
        (ROOT / "artifacts" / "generation" / "generation-latency-metadata.json").read_text(encoding="utf-8")
    )

    warm = [row for row in rows if row["mode"] == "warm"]
    cold = [row for row in rows if row["mode"] == "cold"]
    assert len(rows) == 31
    assert len(warm) == 30
    assert len(cold) == 1

    for row in rows:
        expected_total = (
            float(row["retrieval_ms"])
            + float(row["context_ms"])
            + float(row["generation_wall_ms"])
        )
        assert math.isclose(float(row["end_to_end_ms"]), expected_total, abs_tol=0.01)
        assert int(row["eval_count"]) <= 256
        assert int(row["prompt_eval_count"]) > 0
        assert re.fullmatch(r"[0-9a-f]{64}", row["answer_sha256"])

    warm_end_to_end = [float(row["end_to_end_ms"]) for row in warm]
    expected_mean = round(sum(warm_end_to_end) / len(warm_end_to_end), 3)
    assert math.isclose(float(summary["end_to_end_mean_ms"]), expected_mean, abs_tol=0.001)
    assert float(cold[0]["ollama_load_ms"]) > float(summary["generation_p95_ms"])
    assert metadata["generation_options"]["num_predict"] == 256
    assert metadata["quality_scope"].startswith("latency and token telemetry")


def test_new_evidence_visuals_exist_with_expected_viewports() -> None:
    expected = {
        "rag-reranker-rank-shift.en.svg": (768, 278),
        "rag-reranker-rank-shift-mobile.en.svg": (461, 422),
        "rag-generation-latency.en.svg": (768, 403),
        "rag-generation-latency-mobile.en.svg": (461, 499),
    }
    for name, (width, height) in expected.items():
        path = ROOT / "artifacts" / "visuals" / name
        assert path.exists(), name
        text = path.read_text(encoding="utf-8")
        match = re.search(r'width="([0-9.]+)pt" height="([0-9.]+)pt"', text)
        assert match, name
        assert round(float(match.group(1)) * 4 / 3) == width
        assert round(float(match.group(2)) * 4 / 3) == height
        assert len(text) > 10_000

def test_evidence_svgs_use_stable_generated_ids() -> None:
    unstable = re.compile(r'id="(?:[mp]|image)[0-9a-f]{8,12}"')
    for path in sorted((ROOT / "artifacts" / "visuals").glob("*.svg")):
        assert not unstable.search(path.read_text(encoding="utf-8")), path.name

