"""Derive query-level rank movement caused by cross-encoder reranking."""

from __future__ import annotations

import argparse
import csv
import statistics
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

INPUT = ROOT / "artifacts" / "reranker" / "reranker-per-query.csv"
OUTPUT = ROOT / "artifacts" / "reranker"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def classify(vector: dict[str, str], reranked: dict[str, str]) -> str:
    vector_hit = vector["target_hit5"] == "1"
    reranked_hit = reranked["target_hit5"] == "1"
    vector_rank = int(vector["rank_target"])
    reranked_rank = int(reranked["rank_target"])

    if not vector_hit and reranked_hit:
        return "rescued_into_top5"
    if vector_hit and not reranked_hit:
        return "lost_from_top5"
    if not vector_hit and not reranked_hit:
        return "still_missed"
    if reranked_rank == vector_rank:
        return "unchanged"
    if reranked_rank < vector_rank:
        return "improved_within_top5"
    return "demoted_within_top5"


def target_mrr(rows: list[dict[str, str]]) -> float:
    return statistics.mean(
        1 / int(row["rank_target"]) if int(row["rank_target"]) else 0.0
        for row in rows
    )


def build_shift_rows(rows: list[dict[str, str]]) -> list[dict[str, Any]]:
    indexed: dict[tuple[str, str, str], dict[str, str]] = {}
    for row in rows:
        indexed[(row["embedding_model"], row["mode"], row["qid"])] = row

    output = []
    for (model, mode, qid), vector in sorted(indexed.items()):
        if mode != "vector":
            continue
        reranked = indexed[(model, "vector+cross-encoder", qid)]
        outcome = classify(vector, reranked)
        output.append(
            {
                "embedding_model": model,
                "qid": qid,
                "query_lang": vector["query_lang"],
                "target_lang": vector["target_lang"],
                "cross_lingual": vector["cross_lingual"],
                "vector_rank_target": int(vector["rank_target"]),
                "reranked_rank_target": int(reranked["rank_target"]),
                "vector_target_hit5": int(vector["target_hit5"]),
                "reranked_target_hit5": int(reranked["target_hit5"]),
                "outcome": outcome,
            }
        )
    return output


def summarize_shift(rows: list[dict[str, str]], shift_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in shift_rows:
        grouped[row["embedding_model"]].append(row)

    output = []
    for model, items in sorted(grouped.items()):
        vector_rows = [
            row for row in rows
            if row["embedding_model"] == model and row["mode"] == "vector"
        ]
        reranked_rows = [
            row for row in rows
            if row["embedding_model"] == model and row["mode"] == "vector+cross-encoder"
        ]
        counts: dict[str, int] = defaultdict(int)
        for row in items:
            counts[row["outcome"]] += 1
        output.append(
            {
                "embedding_model": model,
                "queries": len(items),
                "rescued_into_top5": counts["rescued_into_top5"],
                "still_missed": counts["still_missed"],
                "lost_from_top5": counts["lost_from_top5"],
                "improved_within_top5": counts["improved_within_top5"],
                "unchanged": counts["unchanged"],
                "demoted_within_top5": counts["demoted_within_top5"],
                "target_mrr_vector": round(target_mrr(vector_rows), 4),
                "target_mrr_reranked": round(target_mrr(reranked_rows), 4),
            }
        )
    return output


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=INPUT)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()

    rows = read_csv(args.input)
    shift_rows = build_shift_rows(rows)
    summary_rows = summarize_shift(rows, shift_rows)
    write_csv(args.output / "reranker-rank-shift.csv", shift_rows)
    write_csv(args.output / "reranker-shift-summary.csv", summary_rows)
    print(f"wrote {len(shift_rows)} rank-shift rows and {len(summary_rows)} summaries")


if __name__ == "__main__":
    main()
